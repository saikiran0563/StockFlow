export type Role='admin'|'manager'|'sales'|'warehouse'|'viewer';
export interface User {id:number;username:string;role:Role;active:boolean}
export interface Product {id:number;sku:string;name:string;category:string;price_paise:number;reorder_level:number}
export interface Warehouse {id:number;name:string;location:string}
export interface Partner {id:number;name:string;email:string}
export interface Inventory {product_id:number;warehouse_id:number;sku:string;product:string;warehouse:string;on_hand:number;reserved:number;available:number;reorder_level:number}
export interface Item {id:number;product_id:number;quantity:number;price_paise:number}
export interface Order {id:number;customer_id:number;warehouse_id:number;status:string;created_at:string;total_paise:number;items:Item[]}
export interface Movement {id:number;product_id:number;warehouse_id:number;kind:string;physical_delta:number;reserved_delta:number;reason:string;actor_id:number;order_id:number|null;supplier_id:number|null;created_at:string}
export interface Audit {id:number;actor_id:number;action:string;target:string;created_at:string}
export interface Dashboard {products:number;on_hand:number;reserved:number;order_counts:Record<string,number>;low_stock:Inventory[];low_stock_count:number;recent_movements:Movement[]}
