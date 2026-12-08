export interface Product {
  id: number;
  name: string;
  description: string;
  price_minor: number;
  category: string;
  image_url?: string | null;
}

export interface CartItem {
  id: number;
  name: string;
  price_minor: number;
  quantity: number;
  subtotal_minor: number;
}

export interface CartSnapshot {
  items: CartItem[];
  total_minor: number;
}

export interface TelegramProfile {
  id: number;
  username: string | null;
  first_name: string | null;
}

export interface CheckoutPayload {
  customer_name: string;
  phone: string;
  note: string;
}

export interface OrderItem {
  product_id: number | null;
  product_name: string;
  unit_price_minor: number;
  quantity: number;
}

export interface Order {
  id: number;
  customer_name: string;
  phone: string;
  note: string;
  status: "pending" | "accepted" | "completed" | "cancelled" | string;
  total_minor: number;
  created_at: string;
  items: OrderItem[];
}
