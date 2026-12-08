import csv, io
from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func, text, delete
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from .db import get_db
from .models import User, Product, Warehouse, Customer, Supplier, Order, Balance, Movement, Audit, AuthSession
from .schemas import ProductIn, WarehouseIn, PartnerIn, UserIn, OrderIn, StockIn, PasswordChange, AccountStatus
from .security import current_user, require, verify_password, hash_password, token, DUMMY, active_session
from .config import PRODUCTION, DEMO_PASSWORD, CORS_ORIGINS
from .rate_limit import login_limiter
from .services import found, audit, move, create_order, transition

app = FastAPI(title='StockFlow API', version='1.1.0', docs_url=None if PRODUCTION else '/docs', redoc_url=None if PRODUCTION else '/redoc', openapi_url=None if PRODUCTION else '/openapi.json')
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=['GET','POST','PUT'], allow_headers=['Authorization','Content-Type'])
@app.middleware('http')
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'no-referrer'
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response

@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={'detail':[
        {'loc': list(e['loc']), 'msg': e['msg'], 'type': e['type']} for e in exc.errors()
    ]})

@app.exception_handler(IntegrityError)
def integrity_error(request: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={'detail':'Duplicate or invalid database record'})
@app.exception_handler(OperationalError)
def operational_error(request: Request, exc: OperationalError):
    return JSONResponse(status_code=503, content={'detail':'Database temporarily unavailable; refresh and retry'})

def record(obj):
    return {col.name:getattr(obj,col.name) for col in obj.__table__.columns if col.name!='password_hash'}
def order_record(obj):
    return {**record(obj),'items':[record(i) for i in obj.items], 'total_paise':sum(i.quantity*i.price_paise for i in obj.items)}
def page(db, model, limit, offset, condition=None):
    stmt=select(model)
    if condition is not None: stmt=stmt.where(condition)
    return [record(o) for o in db.scalars(stmt.order_by(model.id.desc()).offset(offset).limit(limit)).all()]
def add(db, user, model, data):
    obj=model(**data); db.add(obj); db.flush(); audit(db,user,'CREATE',f'{model.__tablename__}:{obj.id}'); db.commit(); return record(obj)
read = Depends(current_user)
write_catalog = Depends(require('admin','manager'))
sales = Depends(require('admin','manager','sales'))
warehouse = Depends(require('admin','manager','warehouse'))
admin = Depends(require('admin'))
DB = Depends(get_db)
L = Query(100,ge=1,le=100)
O = Query(0,ge=0)

@app.get('/health')
def health(db: Session=DB):
    db.execute(text('SELECT 1')); return {'status':'ok'}
@app.post('/api/auth/login')
def login(request: Request, form: OAuth2PasswordRequestForm=Depends(), db: Session=DB):
    if PRODUCTION:
        retry = login_limiter.retry_after(request.client.host if request.client else 'unknown')
        if retry:
            raise HTTPException(429, 'Too many login attempts', headers={'Retry-After': str(retry)})
    if len(form.username) > 80 or len(form.password) > 128 or (PRODUCTION and form.password == DEMO_PASSWORD):
        raise HTTPException(401,'Invalid credentials',headers={'WWW-Authenticate':'Bearer'})
    user=db.scalar(select(User).where(User.username==form.username).with_for_update())
    if not verify_password(form.password,user.password_hash if user else DUMMY) or not user or not user.active:
        raise HTTPException(401,'Invalid credentials',headers={'WWW-Authenticate':'Bearer'})
    return {'access_token':token(user, db),'token_type':'bearer'}
@app.post('/api/auth/logout')
def logout(session: AuthSession=Depends(active_session), db: Session=DB):
    db.delete(session)
    db.commit()
    return {'status':'ok'}

@app.get('/api/auth/me')
def me(user: User=read): return record(user)
@app.get('/api/users')
def users(user: User=admin,db: Session=DB,limit:int=L,offset:int=O): return page(db,User,limit,offset)
@app.post('/api/users',status_code=201)
def new_user(data:UserIn,user:User=admin,db:Session=DB):
    if PRODUCTION and data.password == DEMO_PASSWORD:
        raise HTTPException(422, 'Demo password is prohibited')
    return add(db,user,User,{'username':data.username,'role':data.role,'password_hash':hash_password(data.password),'active':True})
@app.post('/api/auth/change-password')
def change_password(data: PasswordChange, user: User=read, db: Session=DB):
    account = db.scalar(select(User).where(User.id == user.id).with_for_update().execution_options(populate_existing=True))
    if not account.active or not verify_password(data.current_password, account.password_hash):
        raise HTTPException(403, 'Current password is incorrect or account is disabled')
    if data.new_password == data.current_password or (PRODUCTION and data.new_password == DEMO_PASSWORD):
        raise HTTPException(422, 'Choose a different non-demo password')
    account.password_hash = hash_password(data.new_password)
    db.execute(delete(AuthSession).where(AuthSession.user_id == account.id))
    audit(db, user, 'PASSWORD_CHANGED', f'users:{account.id}')
    db.commit()
    return {'status':'ok'}

@app.put('/api/users/{ident}/status')
def account_status(ident: int, data: AccountStatus, user: User=admin, db: Session=DB):
    account = db.scalar(select(User).where(User.id == ident).with_for_update().execution_options(populate_existing=True))
    if account is None:
        raise HTTPException(404, 'User not found')
    # Protect administrators from accidental lockout; only manage non-admin staff.
    if account.role == 'admin':
        raise HTTPException(403, 'Administrator accounts cannot be disabled or re-enabled here')
    account.active = data.active
    db.execute(delete(AuthSession).where(AuthSession.user_id == ident))
    audit(db, user, 'ACCOUNT_ENABLED' if data.active else 'ACCOUNT_DISABLED', f'users:{ident}')
    db.commit()
    return record(account)

@app.get('/api/products')
def products(user:User=read,db:Session=DB,limit:int=L,offset:int=O,search:str=''):
    return page(db,Product,limit,offset, (Product.name.ilike(f'%{search}%') | Product.sku.ilike(f'%{search}%')) if search else None)
@app.post('/api/products',status_code=201)
def new_product(data:ProductIn,user:User=write_catalog,db:Session=DB): return add(db,user,Product,data.model_dump())
@app.put('/api/products/{ident}')
def edit_product(ident:int,data:ProductIn,user:User=write_catalog,db:Session=DB):
    p=found(db,Product,ident)
    for k,v in data.model_dump().items(): setattr(p,k,v)
    audit(db,user,'UPDATE',f'products:{ident}');db.commit();return record(p)
@app.get('/api/warehouses')
def warehouses(user:User=read,db:Session=DB,limit:int=L,offset:int=O): return page(db,Warehouse,limit,offset)
@app.post('/api/warehouses',status_code=201)
def new_warehouse(data:WarehouseIn,user:User=write_catalog,db:Session=DB): return add(db,user,Warehouse,data.model_dump())
@app.get('/api/customers')
def customers(user:User=read,db:Session=DB,limit:int=L,offset:int=O): return page(db,Customer,limit,offset)
@app.post('/api/customers',status_code=201)
def new_customer(data:PartnerIn,user:User=sales,db:Session=DB): return add(db,user,Customer,data.model_dump())
@app.get('/api/suppliers')
def suppliers(user:User=read,db:Session=DB,limit:int=L,offset:int=O): return page(db,Supplier,limit,offset)
@app.post('/api/suppliers',status_code=201)
def new_supplier(data:PartnerIn,user:User=write_catalog,db:Session=DB): return add(db,user,Supplier,data.model_dump())

def inventory_rows(db,warehouse_id=None):
    stmt=select(Balance,Product,Warehouse).join(Product).join(Warehouse)
    if warehouse_id:stmt=stmt.where(Balance.warehouse_id==warehouse_id)
    return [{**record(b),'available':b.on_hand-b.reserved,'sku':p.sku,'product':p.name,'warehouse':w.name,'reorder_level':p.reorder_level} for b,p,w in db.execute(stmt.order_by(Product.name,Warehouse.name))]
@app.get('/api/inventory')
def inventory(user:User=read,db:Session=DB,warehouse_id:int|None=None,limit:int=L,offset:int=O): return inventory_rows(db,warehouse_id)[offset:offset+limit]

def stock(db,user,data,kind):
    if data.quantity==0 or (kind=='RECEIPT' and data.quantity<0): raise HTTPException(422,'Invalid stock quantity')
    if kind=='ADJUSTMENT' and data.supplier_id: raise HTTPException(422,'Supplier is for receipts only')
    found(db,Product,data.product_id); found(db,Warehouse,data.warehouse_id)
    if data.supplier_id: found(db,Supplier,data.supplier_id)
    move(db,user,data.product_id,data.warehouse_id,data.quantity,0,kind,data.reason,supplier_id=data.supplier_id)
    db.commit(); return {'status':'ok'}
@app.post('/api/inventory/receipts',status_code=201)
def receipt(data:StockIn,user:User=warehouse,db:Session=DB): return stock(db,user,data,'RECEIPT')
@app.post('/api/inventory/adjustments',status_code=201)
def adjustment(data:StockIn,user:User=write_catalog,db:Session=DB): return stock(db,user,data,'ADJUSTMENT')
@app.get('/api/movements')
def movements(user:User=read,db:Session=DB,limit:int=L,offset:int=O): return page(db,Movement,limit,offset)
@app.get('/api/audit')
def audits(user:User=write_catalog,db:Session=DB,limit:int=L,offset:int=O): return page(db,Audit,limit,offset)
@app.get('/api/orders')
def orders(user:User=read,db:Session=DB,limit:int=L,offset:int=O,status:str|None=None):
    stmt=select(Order)
    if status: stmt=stmt.where(Order.status==status)
    return [order_record(o) for o in db.scalars(stmt.order_by(Order.id.desc()).offset(offset).limit(limit)).all()]
@app.get('/api/orders/{ident}')
def get_order(ident:int,user:User=read,db:Session=DB): return order_record(found(db,Order,ident))
@app.post('/api/orders',status_code=201)
def new_order(data:OrderIn,user:User=sales,db:Session=DB): return order_record(create_order(db,user,data))
@app.post('/api/orders/{ident}/confirm')
def confirm(ident:int,user:User=sales,db:Session=DB): return order_record(transition(db,user,ident,'confirm'))
@app.post('/api/orders/{ident}/ship')
def ship(ident:int,user:User=warehouse,db:Session=DB): return order_record(transition(db,user,ident,'ship'))
@app.post('/api/orders/{ident}/cancel')
def cancel(ident:int,user:User=sales,db:Session=DB): return order_record(transition(db,user,ident,'cancel'))
@app.get('/api/dashboard')
def dashboard(user:User=read,db:Session=DB):
    rows=inventory_rows(db); counts=dict(db.execute(select(Order.status,func.count(Order.id)).group_by(Order.status)).all())
    low=[r for r in rows if r['available']<=r['reorder_level']]
    return {'products':db.scalar(select(func.count(Product.id))), 'on_hand':sum(r['on_hand'] for r in rows),'reserved':sum(r['reserved'] for r in rows),'order_counts':counts,'low_stock':low[:20], 'low_stock_count':len(low),'recent_movements':page(db,Movement,8,0)}
@app.get('/api/reports/inventory.csv')
def export(user:User=read,db:Session=DB):
    stream=io.StringIO(); fields=['sku','product','warehouse','on_hand','reserved','available','reorder_level']; writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader()
    for row in inventory_rows(db):
        # Prevent spreadsheet formula injection from untrusted text fields.
        writer.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r','\n')) else v) for k,v in row.items()})
    return StreamingResponse(iter([stream.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=inventory.csv'})
