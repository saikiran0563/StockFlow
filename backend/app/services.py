from fastapi import HTTPException
from sqlalchemy import update, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from .models import Balance, Order, OrderItem, Product, Warehouse, Customer, Supplier, Movement, Audit

def found(db, model, ident):
    obj = db.get(model, ident)
    if obj is None:
        raise HTTPException(404, f'{model.__name__} not found')
    return obj

def audit(db, user, action, target):
    db.add(Audit(actor_id=user.id, action=action, target=target))

def move(db, user, product_id, warehouse_id, physical, reserved, kind, reason, order_id=None, supplier_id=None):
    # Upsert zero row, then conditional atomic update; no stale read/modify/write.
    insert = pg_insert if db.bind.dialect.name == 'postgresql' else sqlite_insert
    db.execute(insert(Balance).values(product_id=product_id, warehouse_id=warehouse_id, on_hand=0, reserved=0).on_conflict_do_nothing(index_elements=['product_id','warehouse_id']))
    result = db.execute(update(Balance).where(Balance.product_id==product_id, Balance.warehouse_id==warehouse_id,
        Balance.on_hand+physical >= 0, Balance.reserved+reserved >= 0,
        Balance.on_hand+physical >= Balance.reserved+reserved).values(on_hand=Balance.on_hand+physical, reserved=Balance.reserved+reserved))
    if result.rowcount != 1:
        raise HTTPException(409, f'Insufficient stock for product {product_id}')
    db.add(Movement(product_id=product_id, warehouse_id=warehouse_id, physical_delta=physical, reserved_delta=reserved,
        kind=kind, reason=reason, order_id=order_id, supplier_id=supplier_id, actor_id=user.id))

def create_order(db, user, data):
    found(db, Customer, data.customer_id)
    found(db, Warehouse, data.warehouse_id)
    if len({i.product_id for i in data.items}) != len(data.items):
        raise HTTPException(422,'Duplicate products in order')
    order = Order(customer_id=data.customer_id, warehouse_id=data.warehouse_id, created_by=user.id)
    for item in data.items:
        product = found(db, Product, item.product_id)
        order.items.append(OrderItem(product_id=product.id, quantity=item.quantity, price_paise=product.price_paise))
    db.add(order); db.flush()
    audit(db,user,'ORDER_CREATED',f'order:{order.id}')
    db.commit()
    return order

def transition(db, user, ident, action):
    order = found(db, Order, ident)
    before = order.status
    allowed = {'confirm':({'DRAFT'},'CONFIRMED'), 'ship':({'CONFIRMED'},'SHIPPED'), 'cancel':({'DRAFT','CONFIRMED'},'CANCELLED')}
    states, after = allowed[action]
    if before not in states:
        raise HTTPException(409,f'Cannot {action} a {before} order')
    changed = db.execute(update(Order).where(Order.id==ident, Order.status==before).values(status=after))
    if changed.rowcount != 1:
        raise HTTPException(409,'Order changed concurrently; refresh')
    for item in sorted(order.items, key=lambda i:i.product_id):
        q = item.quantity
        if action=='confirm': physical,reserved,kind = 0,q,'RESERVATION'
        elif action=='ship': physical,reserved,kind = -q,-q,'SHIPMENT'
        elif before=='CONFIRMED': physical,reserved,kind = 0,-q,'RELEASE'
        else: continue
        move(db,user,item.product_id,order.warehouse_id,physical,reserved,kind,action,order.id)
    audit(db,user,f'ORDER_{after}',f'order:{ident}')
    db.commit()
    return order
