from typing import Annotated, Literal
from pydantic import BaseModel, Field, StringConstraints, ConfigDict
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Positive = Annotated[int, Field(gt=0, le=1000000)]
class ProductIn(BaseModel):
    sku: Short
    name: Text
    category: Text
    price_paise: int = Field(ge=0, le=100000000)
    reorder_level: int = Field(ge=0, le=1000000)
class WarehouseIn(BaseModel):
    name: Text
    location: Text
class PartnerIn(BaseModel):
    name: Text
    email: str = Field(min_length=3, max_length=160, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
class UserIn(BaseModel):
    username: Short
    password: str = Field(min_length=12, max_length=128)
    role: Literal['admin','manager','sales','warehouse','viewer']
class ItemIn(BaseModel):
    product_id: Positive
    quantity: Positive
class OrderIn(BaseModel):
    customer_id: Positive
    warehouse_id: Positive
    items: list[ItemIn] = Field(min_length=1, max_length=100)
class StockIn(BaseModel):
    product_id: Positive
    warehouse_id: Positive
    quantity: int = Field(ge=-1000000, le=1000000)
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=250)]
    supplier_id: Positive | None = None

class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)

class AccountStatus(BaseModel):
    active: bool
