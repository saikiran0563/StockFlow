import argparse
from sqlalchemy import select
from .db import Session
from .models import User, Product, Warehouse, Customer, Supplier, Balance, Movement
from .security import hash_password
from .config import PRODUCTION, DEMO_PASSWORD

def seed():
    if PRODUCTION:
        raise RuntimeError('Demo seeding is disabled in production')
    with Session() as db:
        if db.scalar(select(User.id).limit(1)) is not None:
            print('Users already exist; demo seed skipped.'); return
        users=[User(username=r,role=r,password_hash=hash_password(DEMO_PASSWORD),active=True) for r in ['admin','manager','sales','warehouse','viewer']]
        db.add_all(users); db.flush()
        warehouses=[Warehouse(name='Hyderabad Central',location='Hyderabad'),Warehouse(name='Secunderabad Hub',location='Secunderabad')]
        products=[Product(sku=s,name=n,category=c,price_paise=p,reorder_level=t) for s,n,c,p,t in [('EL-101','USB-C Dock','Electronics',249900,10),('EL-102','Wireless Mouse','Electronics',79900,15),('OF-201','Desk Organizer','Office',45000,10),('OF-202','A4 Paper Box','Office',125000,20),('PK-301','Shipping Carton','Packaging',6500,25)]]
        db.add_all(warehouses+products+[Customer(name='Apex Retail',email='orders@apex.example'),Customer(name='Metro Traders',email='buy@metro.example'),Supplier(name='Northstar Supply',email='sales@northstar.example')]);db.flush()
        for w in warehouses:
            for p,q in zip(products,[70,45,8,60,100]):
                db.add(Balance(product_id=p.id,warehouse_id=w.id,on_hand=q,reserved=0))
                db.add(Movement(product_id=p.id,warehouse_id=w.id,actor_id=users[0].id,kind='RECEIPT',physical_delta=q,reserved_delta=0,reason='Opening demo stock'))
        db.commit(); print('Demo users and stock created.')
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--demo',action='store_true');parser.add_argument('--admin',action='store_true');args=parser.parse_args()
    if args.demo:seed()
    elif args.admin:
        import getpass
        username=input('Admin username: ').strip(); password=getpass.getpass('Password (12+ characters): ')
        if not 1<=len(username)<=50 or not 12<=len(password)<=128 or (PRODUCTION and password == DEMO_PASSWORD): raise SystemExit('Invalid username or password length')
        with Session() as db:
            db.add(User(username=username,password_hash=hash_password(password),role='admin',active=True));db.commit()
    else:parser.error('Specify --demo or --admin')
