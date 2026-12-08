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

# Explicit business permission matrix. The test inventory also guards against
# accidentally adding a new API route without documenting its access policy.
ALL = {'admin', 'manager', 'sales', 'warehouse', 'viewer'}
CATALOG = {'admin', 'manager'}
SALES = {'admin', 'manager', 'sales'}
WAREHOUSE = {'admin', 'manager', 'warehouse'}
READ_ROUTES = [
    '/api/auth/me', '/api/products', '/api/warehouses', '/api/customers',
    '/api/suppliers', '/api/inventory', '/api/movements', '/api/orders',
    '/api/orders/{ident}', '/api/dashboard', '/api/reports/inventory.csv',
]
MATRIX = [('GET', path, ALL) for path in READ_ROUTES] + [
    ('GET', '/api/users', {'admin'}),
    ('GET', '/api/audit', CATALOG),
    ('POST', '/api/users', {'admin'}),
    ('POST', '/api/products', CATALOG),
    ('PUT', '/api/products/{ident}', CATALOG),
    ('POST', '/api/warehouses', CATALOG),
    ('POST', '/api/customers', SALES),
    ('POST', '/api/suppliers', CATALOG),
    ('POST', '/api/inventory/receipts', WAREHOUSE),
    ('POST', '/api/inventory/adjustments', CATALOG),
    ('POST', '/api/orders', SALES),
    ('POST', '/api/orders/{ident}/confirm', SALES),
    ('POST', '/api/orders/{ident}/ship', WAREHOUSE),
    ('POST', '/api/orders/{ident}/cancel', SALES),
    ('POST', '/api/auth/logout', ALL),
    ('POST', '/api/auth/change-password', ALL),
    ('PUT', '/api/users/{ident}/status', {'admin'}),
]

def test_permission_matrix_covers_all_api_routes():
    actual = {(method, route.path) for route in app.routes
              if route.path.startswith('/api/') for method in route.methods}
    expected = {(method, path) for method, path, _ in MATRIX}
    assert actual == expected | {('POST', '/api/auth/login')}

def matrix_payload(path, role):
    if path == '/api/auth/change-password':
        return {'current_password': 'incorrect', 'new_password': 'MatrixNewPassword123!'}
    if path == '/api/users/{ident}/status':
        return {'active': False}
    if path == '/api/users':
        return {'username': 'matrix_' + role, 'password': 'MatrixTestPassword123!', 'role': 'viewer'}
    if path.startswith('/api/products'):
        return {'sku': 'RBAC-' + role, 'name': 'Matrix product', 'category': 'Test', 'price_paise': 100, 'reorder_level': 0}
    if path == '/api/warehouses':
        return {'name': 'Matrix warehouse ' + role, 'location': 'Test'}
    if path in ('/api/customers', '/api/suppliers'):
        return {'name': 'Matrix ' + role, 'email': role + '@example.test'}
    if path.startswith('/api/inventory/'):
        return {'product_id': 1, 'warehouse_id': 1, 'quantity': 1, 'reason': 'RBAC test'}
    if path == '/api/orders':
        return {'customer_id': 1, 'warehouse_id': 1, 'items': [{'product_id': 1, 'quantity': 1}]}
    return {}

@pytest.mark.parametrize('method,path,allowed', MATRIX)
def test_role_permission_matrix(client, auth, method, path, allowed):
    # Missing IDs deliberately exercise authorization before resource lookup.
    # Existing workflow tests exercise successful transitions with real orders.
    url = path.replace('{ident}', '2147483647')
    for role in sorted(ALL | {'anonymous'}):
        headers = auth.get(role, {})
        if path == '/api/auth/logout' and role != 'anonymous':
            # Do not invalidate the shared test fixture's sessions.
            login = client.post('/api/auth/login', data={'username': role, 'password': 'StockFlowDemo123!'})
            assert login.status_code == 200
            headers = {'Authorization': 'Bearer ' + login.json()['access_token']}
        kwargs = {'json': matrix_payload(path, role)} if method != 'GET' else {}
        response = client.request(method, url, headers=headers, **kwargs)
        expected = 401 if role == 'anonymous' else 403 if role not in allowed else 403 if path == '/api/auth/change-password' else 404 if '{ident}' in path else 201 if method == 'POST' and path != '/api/auth/logout' else 200
        assert response.status_code == expected, (role, method, path, response.text)

def test_logout_revokes_only_current_session(client):
    def sign_in():
        r = client.post('/api/auth/login', data={'username': 'viewer', 'password': 'StockFlowDemo123!'})
        assert r.status_code == 200
        return {'Authorization': 'Bearer ' + r.json()['access_token']}
    first, second = sign_in(), sign_in()
    assert first != second
    assert client.post('/api/auth/logout', headers=first).status_code == 200
    assert client.get('/api/dashboard', headers=first).status_code == 401
    assert client.post('/api/auth/logout', headers=first).status_code == 401
    assert client.get('/api/dashboard', headers=second).status_code == 200
    assert client.post('/api/auth/logout', headers=second).status_code == 200

def test_invalid_and_expired_tokens(client):
    import jwt
    from app.security import SECRET
    from datetime import datetime, timezone
    payload = {'sub': '1', 'iss': 'stockflow', 'jti': 'unknown-session',
               'exp': int(datetime.now(timezone.utc).timestamp()) + 60}
    for token_value in ('invalid', jwt.encode(payload, SECRET, algorithm='HS256'),
                        jwt.encode({**payload, 'exp': 1}, SECRET, algorithm='HS256')):
        assert client.get('/api/dashboard', headers={'Authorization': 'Bearer ' + token_value}).status_code == 401

def test_role_is_rechecked_and_disabled_account_denied(client, auth):
    from app.models import User
    with Session() as db:
        viewer = db.scalar(select(User).where(User.username == 'viewer'))
        viewer.role = 'manager'
        db.commit()
    try:
        assert client.get('/api/audit', headers=auth['viewer']).status_code == 200
        with Session() as db:
            viewer = db.scalar(select(User).where(User.username == 'viewer'))
            viewer.active = False
            db.commit()
        assert client.get('/api/dashboard', headers=auth['viewer']).status_code == 401
        assert client.post('/api/auth/login', data={'username': 'viewer', 'password': 'StockFlowDemo123!'}).status_code == 401
    finally:
        with Session() as db:
            viewer = db.scalar(select(User).where(User.username == 'viewer'))
            viewer.role = 'viewer'
            viewer.active = True
            db.commit()

def test_account_lifecycle(client, auth):
    create = client.post('/api/users', headers=auth['admin'], json={
        'username': 'lifecycle_staff', 'password': 'LifecycleOriginal123!', 'role': 'viewer'})
    assert create.status_code == 201, create.text
    ident = create.json()['id']
    def login(password):
        response = client.post('/api/auth/login', data={'username': 'lifecycle_staff', 'password': password})
        return response
    def headers(response):
        assert response.status_code == 200, response.text
        return {'Authorization': 'Bearer ' + response.json()['access_token']}
    one = headers(login('LifecycleOriginal123!'))
    two = headers(login('LifecycleOriginal123!'))
    changed = client.post('/api/auth/change-password', headers=one, json={
        'current_password': 'LifecycleOriginal123!', 'new_password': 'LifecycleReplacement123!'})
    assert changed.status_code == 200, changed.text
    for session in (one, two):
        assert client.get('/api/dashboard', headers=session).status_code == 401
    assert login('LifecycleOriginal123!').status_code == 401
    three = headers(login('LifecycleReplacement123!'))
    endpoint = f'/api/users/{ident}/status'
    assert client.put(endpoint, headers=auth['manager'], json={'active': False}).status_code == 403
    assert client.put(endpoint, headers=auth['admin'], json={'active': False}).status_code == 200
    assert client.get('/api/dashboard', headers=three).status_code == 401
    assert login('LifecycleReplacement123!').status_code == 401
    assert client.put(endpoint, headers=auth['admin'], json={'active': True}).status_code == 200
    assert client.get('/api/dashboard', headers=three).status_code == 401
    assert login('LifecycleReplacement123!').status_code == 200
    admin_id = client.get('/api/auth/me', headers=auth['admin']).json()['id']
    assert client.put(f'/api/users/{admin_id}/status', headers=auth['admin'], json={'active': False}).status_code == 403

def test_login_throttle(client, monkeypatch):
    from app import main
    from app.rate_limit import LoginLimiter
    monkeypatch.setattr(main, 'PRODUCTION', True)
    monkeypatch.setattr(main, 'login_limiter', LoginLimiter(per_client=2, total=3))
    for _ in range(2):
        r = client.post('/api/auth/login', data={'username': 'unknown', 'password': 'invalid'})
        assert r.status_code == 401
    r = client.post('/api/auth/login', data={'username': 'unknown', 'password': 'invalid'})
    assert r.status_code == 429
    assert int(r.headers['Retry-After']) > 0

def test_production_demo_password_blocked(client, auth, monkeypatch):
    from app import main
    from app.rate_limit import LoginLimiter
    monkeypatch.setattr(main, 'PRODUCTION', True)
    monkeypatch.setattr(main, 'login_limiter', LoginLimiter())
    assert client.post('/api/auth/login', data={'username': 'admin', 'password': 'StockFlowDemo123!'}).status_code == 401
    assert client.post('/api/users', headers=auth['admin'], json={
        'username': 'unsafe_demo', 'password': 'StockFlowDemo123!', 'role': 'viewer'}).status_code == 422

def test_validation_does_not_echo_password(client, auth):
    r = client.post('/api/auth/change-password', headers=auth['viewer'], json={
        'current_password': 'old', 'new_password': 'TooShort'})
    assert r.status_code == 422
    assert 'TooShort' not in r.text
    assert r.headers['Cache-Control'] == 'no-store'

@pytest.mark.parametrize('override', [
    {'JWT_SECRET': ''},
    {'DATABASE_URL': 'sqlite:///unsafe.db'},
    {'DEMO_SEED': 'true'},
    {'CORS_ORIGINS': '*'},
    {'CORS_ORIGINS': 'http://example.test'},
])
def test_unsafe_production_config_rejected(override):
    import os, subprocess, sys
    env = {**os.environ, 'STOCKFLOW_MODE': 'production',
           'JWT_SECRET': 'test-example-configuration-only-0123456789XYZ',
           'DATABASE_URL': 'postgresql+psycopg://user:password@localhost/db',
           'DEMO_SEED': 'false', 'CORS_ORIGINS': 'https://example.test', **override}
    result = subprocess.run([sys.executable, '-c', 'import app.config'], env=env, capture_output=True, text=True)
    assert result.returncode != 0, override
    assert 'RuntimeError' in result.stderr

def test_safe_production_config_accepted():
    import os, subprocess, sys
    env = {**os.environ, 'STOCKFLOW_MODE': 'production',
           'JWT_SECRET': 'test-example-configuration-only-0123456789XYZ',
           'DATABASE_URL': 'postgresql+psycopg://user:password@localhost/db',
           'DEMO_SEED': 'false', 'CORS_ORIGINS': 'https://example.test'}
    result = subprocess.run([sys.executable, '-c', 'from app.config import PRODUCTION; assert PRODUCTION'], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
