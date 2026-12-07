import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app
from app.db import Base,engine,Session
from app.seed import seed
from app.models import Balance,Movement

@pytest.fixture(scope='module')
def client():
    Base.metadata.create_all(engine);seed()
    with TestClient(app) as c:yield c
    engine.dispose()

@pytest.fixture(scope='module')
def auth(client):
    result={}
    for role in ['admin','manager','sales','warehouse','viewer']:
        r=client.post('/api/auth/login',data={'username':role,'password':'StockFlowDemo123!'})
        assert r.status_code==200
        result[role]={'Authorization':'Bearer '+r.json()['access_token']}
    return result

def make(c,a,items):
    r=c.post('/api/orders',headers=a['sales'],json={'customer_id':1,'warehouse_id':1,'items':[{'product_id':p,'quantity':q} for p,q in items]})
    assert r.status_code==201,r.text
    return r.json()['id']
def balance(c,a,p=1):
    return next(x for x in c.get('/api/inventory?warehouse_id=1',headers=a['admin']).json() if x['product_id']==p)
def action(c,a,i,op,role='sales'):
    return c.post(f'/api/orders/{i}/{op}',headers=a[role])

def test_authentication(client,auth):
    assert client.get('/api/products').status_code==401
    assert client.post('/api/auth/login',data={'username':'admin','password':'incorrect'}).status_code==401
    assert client.get('/api/auth/me',headers=auth['sales']).json()['role']=='sales'
    assert 'password_hash' not in client.get('/api/users',headers=auth['admin']).json()[0]

def test_permissions(client,auth):
    assert client.get('/api/users',headers=auth['viewer']).status_code==403
    assert client.post('/api/inventory/adjustments',headers=auth['warehouse'],json={'product_id':1,'warehouse_id':1,'quantity':-1,'reason':'damage'}).status_code==403
    assert client.post('/api/orders',headers=auth['viewer'],json={'customer_id':1,'warehouse_id':1,'items':[{'product_id':1,'quantity':1}]}).status_code==403

def test_order_reserve_ship(client,auth):
    before=balance(client,auth);i=make(client,auth,[(1,7)])
    assert action(client,auth,i,'ship','warehouse').status_code==409
    assert action(client,auth,i,'confirm').json()['status']=='CONFIRMED'
    reserved=balance(client,auth)
    assert reserved['available']==before['available']-7 and reserved['on_hand']==before['on_hand']
    assert action(client,auth,i,'confirm').status_code==409
    assert action(client,auth,i,'ship').status_code==403
    assert action(client,auth,i,'ship','warehouse').json()['status']=='SHIPPED'
    after=balance(client,auth)
    assert after['on_hand']==before['on_hand']-7 and after['reserved']==before['reserved']
    assert action(client,auth,i,'cancel').status_code==409

def test_cancel_releases(client,auth):
    before=balance(client,auth);i=make(client,auth,[(1,4)])
    assert action(client,auth,i,'confirm').status_code==200
    assert action(client,auth,i,'cancel').status_code==200
    assert balance(client,auth)==before
    assert action(client,auth,i,'cancel').status_code==409

def test_multiline_rollback(client,auth):
    before=balance(client,auth);i=make(client,auth,[(1,2),(3,9999)])
    assert action(client,auth,i,'confirm').status_code==409
    assert balance(client,auth)==before
    assert client.get(f'/api/orders/{i}',headers=auth['sales']).json()['status']=='DRAFT'
    assert not any(x['order_id']==i for x in client.get('/api/movements',headers=auth['sales']).json())

def test_adjustment_and_receipt(client,auth):
    before=balance(client,auth);payload={'product_id':1,'warehouse_id':1,'quantity':10,'reason':'New delivery','supplier_id':1}
    assert client.post('/api/inventory/receipts',json=payload,headers=auth['warehouse']).status_code==201
    assert balance(client,auth)['on_hand']==before['on_hand']+10
    payload.update(quantity=-9999,supplier_id=None)
    assert client.post('/api/inventory/adjustments',json=payload,headers=auth['manager']).status_code==409
    payload.update(quantity=-1)
    assert client.post('/api/inventory/adjustments',json=payload,headers=auth['manager']).status_code==201
    assert balance(client,auth)['on_hand']==before['on_hand']+9

def test_no_overreservation(client,auth):
    available=balance(client,auth)['available'];a=make(client,auth,[(1,available)]);b=make(client,auth,[(1,1)])
    assert action(client,auth,a,'confirm').status_code==200
    assert action(client,auth,b,'confirm').status_code==409
    assert balance(client,auth)['available']==0
    assert action(client,auth,a,'cancel').status_code==200

def test_validation_and_uniqueness(client,auth):
    data={'sku':'EL-101','name':'Duplicate','category':'Test','price_paise':1,'reorder_level':0}
    assert client.post('/api/products',json=data,headers=auth['admin']).status_code==409
    data['sku']='BAD';data['price_paise']=-10
    assert client.post('/api/products',json=data,headers=auth['admin']).status_code==422
    assert client.post('/api/orders',json={'customer_id':1,'warehouse_id':1,'items':[{'product_id':1,'quantity':0}]},headers=auth['sales']).status_code==422

def test_ledger_reconciles_and_export(client,auth):
    with Session() as db:
        for b in db.scalars(select(Balance)):
            entries=db.scalars(select(Movement).where(Movement.product_id==b.product_id,Movement.warehouse_id==b.warehouse_id)).all()
            assert sum(x.physical_delta for x in entries)==b.on_hand
            assert sum(x.reserved_delta for x in entries)==b.reserved
    r=client.get('/api/reports/inventory.csv',headers=auth['viewer']);assert r.status_code==200 and 'available' in r.text
    assert client.get('/api/dashboard',headers=auth['viewer']).status_code==200
    assert client.get('/api/audit',headers=auth['manager']).json()

def test_concurrent_reservations_postgresql(client, auth):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    if engine.dialect.name != "postgresql":
        pytest.skip("Requires disposable PostgreSQL test database")
    available = balance(client, auth)["available"]
    assert available > 0
    ids = [make(client, auth, [(1, available)]) for _ in range(2)]
    barrier = Barrier(2)

    def confirm_order(ident):
        barrier.wait(timeout=10)
        return action(client, auth, ident, "confirm").status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(confirm_order, ids))
    assert sorted(codes) == [200, 409]
    assert balance(client, auth)["available"] == 0
    winner = ids[codes.index(200)]
    assert action(client, auth, winner, "cancel").status_code == 200
    assert balance(client, auth)["available"] == available
