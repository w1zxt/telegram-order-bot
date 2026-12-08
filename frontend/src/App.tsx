import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api, getTelegramInitData } from "./api";
import { cartTotal, formatPrice } from "./lib/format";
import type { CartItem, CartSnapshot, CheckoutPayload, Order, Product, TelegramProfile } from "./types";
import "./styles.css";

type View = "catalog" | "cart" | "orders";

const CURRENCY = import.meta.env.VITE_CURRENCY || "RUB";

const DEMO_PRODUCTS: Product[] = [
  {
    id: 1,
    name: "Кофейный набор",
    description: "Всё для спокойного утра: чашка, дрип-пакеты и открытка",
    price_minor: 129000,
    category: "Наборы",
  },
  {
    id: 2,
    name: "Термокружка",
    description: "Держит тепло и помещается в сумку на каждый день",
    price_minor: 89000,
    category: "Аксессуары",
  },
  {
    id: 3,
    name: "Ежедневник",
    description: "Недатированные страницы для планов и заметок",
    price_minor: 65000,
    category: "Канцелярия",
  },
  {
    id: 4,
    name: "Холщовая сумка",
    description: "Плотный хлопок, длинные ручки и простой силуэт",
    price_minor: 79000,
    category: "Аксессуары",
  },
  {
    id: 5,
    name: "Свеча «Тихий вечер»",
    description: "Мягкий аромат дерева и ванили",
    price_minor: 54000,
    category: "Для дома",
  },
  {
    id: 6,
    name: "Набор открыток",
    description: "Шесть минималистичных открыток для близких",
    price_minor: 32000,
    category: "Канцелярия",
  },
];

const EMPTY_CART: CartSnapshot = { items: [], total_minor: 0 };

function categoryEmoji(category: string): string {
  const value = category.toLowerCase();
  if (value.includes("коф") || value.includes("набор")) return "☕";
  if (value.includes("аксесс")) return "✦";
  if (value.includes("канцел")) return "✎";
  if (value.includes("дом")) return "⌂";
  return "✧";
}

function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    pending: "Ожидает подтверждения",
    accepted: "Принят продавцом",
    completed: "Выполнен",
    cancelled: "Отменён",
  };
  return labels[status] ?? status;
}

function ProductCard({ product, onAdd, inCart }: {
  product: Product;
  onAdd: (product: Product) => void;
  inCart: number;
}) {
  return (
    <article className="product-card">
      <div className="product-art">
        {product.image_url ? (
          <img src={product.image_url} alt={product.name} loading="lazy" />
        ) : (
          <div className="product-art-placeholder" aria-hidden="true">
            <span>{categoryEmoji(product.category)}</span>
            <i>{product.category || "SHOPBOT"}</i>
          </div>
        )}
        <span className="product-category">{product.category || "Товар"}</span>
      </div>
      <div className="product-info">
        <h3>{product.name}</h3>
        <p>{product.description}</p>
        <div className="product-bottom">
          <strong>{formatPrice(product.price_minor, CURRENCY)}</strong>
          <button className={inCart ? "add-button added" : "add-button"} onClick={() => onAdd(product)}>
            {inCart ? `В корзине · ${inCart}` : "Добавить +"}
          </button>
        </div>
      </div>
    </article>
  );
}

function EmptyState({ icon, title, description, action }: {
  icon: string;
  title: string;
  description: string;
  action?: { label: string; onClick: () => void };
}) {
  return (
    <div className="empty-state">
      <div className="empty-icon">{icon}</div>
      <h3>{title}</h3>
      <p>{description}</p>
      {action && <button className="secondary-button" onClick={action.onClick}>{action.label}</button>}
    </div>
  );
}

function App() {
  const initData = getTelegramInitData();
  const isTelegram = Boolean(initData);
  const [view, setView] = useState<View>("catalog");
  const [products, setProducts] = useState<Product[]>([]);
  const [cart, setCart] = useState<CartSnapshot>(EMPTY_CART);
  const [orders, setOrders] = useState<Order[]>([]);
  const [profile, setProfile] = useState<TelegramProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [activeCategory, setActiveCategory] = useState("Все");
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [checkout, setCheckout] = useState<CheckoutPayload>({
    customer_name: "",
    phone: "",
    note: "",
  });

  useEffect(() => {
    const webApp = window.Telegram?.WebApp;
    webApp?.ready();
    webApp?.expand();

    if (!isTelegram) {
      setProducts(DEMO_PRODUCTS);
      setLoading(false);
      return;
    }

    let cancelled = false;
    Promise.all([api.products(), api.cart(), api.orders(), api.me()])
      .then(([nextProducts, nextCart, nextOrders, nextProfile]) => {
        if (cancelled) return;
        setProducts(nextProducts);
        setCart(nextCart);
        setOrders(nextOrders);
        setProfile(nextProfile);
        setCheckout((current) => ({
          ...current,
          customer_name: current.customer_name || nextProfile.first_name || "",
        }));
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          setError(cause instanceof Error ? cause.message : "Не удалось загрузить магазин.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isTelegram]);

  const categories = useMemo(
    () => ["Все", ...Array.from(new Set(products.map((product) => product.category).filter(Boolean)))],
    [products],
  );

  const visibleProducts = useMemo(() => {
    const normalized = search.trim().toLocaleLowerCase("ru");
    return products.filter((product) => {
      const matchesCategory = activeCategory === "Все" || product.category === activeCategory;
      const matchesSearch = !normalized ||
        product.name.toLocaleLowerCase("ru").includes(normalized) ||
        product.description.toLocaleLowerCase("ru").includes(normalized);
      return matchesCategory && matchesSearch;
    });
  }, [products, search, activeCategory]);

  const cartCount = cart.items.reduce((total, item) => total + item.quantity, 0);
  const total = cart.total_minor || cartTotal(cart.items);

  function showToast(message: string) {
    setToast(message);
  }

  async function addToCart(product: Product) {
    setError("");
    if (isTelegram) {
      try {
        setCart(await api.addToCart(product.id));
        showToast("Добавлено в корзину");
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Не удалось добавить товар.");
      }
      return;
    }

    setCart((current) => {
      const existing = current.items.find((item) => item.id === product.id);
      const items: CartItem[] = existing
        ? current.items.map((item) =>
            item.id === product.id
              ? { ...item, quantity: item.quantity + 1, subtotal_minor: item.price_minor * (item.quantity + 1) }
              : item,
          )
        : [
            ...current.items,
            {
              id: product.id,
              name: product.name,
              price_minor: product.price_minor,
              quantity: 1,
              subtotal_minor: product.price_minor,
            },
          ];
      return { items, total_minor: cartTotal(items) };
    });
    showToast("Добавлено в демо-корзину");
  }

  async function changeQuantity(productId: number, delta: number) {
    setError("");
    if (isTelegram) {
      try {
        setCart(await api.changeCartQuantity(productId, delta));
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Не удалось изменить количество.");
      }
      return;
    }

    setCart((current) => {
      const items = current.items
        .map((item) => {
          if (item.id !== productId) return item;
          const quantity = item.quantity + delta;
          return quantity > 0
            ? { ...item, quantity, subtotal_minor: item.price_minor * quantity }
            : null;
        })
        .filter((item): item is CartItem => item !== null);
      return { items, total_minor: cartTotal(items) };
    });
  }

  async function clearCart() {
    if (isTelegram) {
      try {
        setCart(await api.clearCart());
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Не удалось очистить корзину.");
      }
      return;
    }
    setCart(EMPTY_CART);
  }

  async function submitOrder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!isTelegram) {
      showToast("Открой магазин в Telegram, чтобы оформить заказ");
      return;
    }
    if (!cart.items.length) return;

    setSubmitting(true);
    setError("");
    try {
      const order = await api.createOrder(checkout);
      setCart(EMPTY_CART);
      setOrders((current) => [order, ...current]);
      setView("orders");
      setCheckout({ customer_name: profile?.first_name ?? "", phone: "", note: "" });
      showToast(`Заказ #${order.id} отправлен продавцу`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Не удалось оформить заказ.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="app-shell">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />

      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">s<span>.</span></div>
          <div>
            <div className="brand-kicker">TELEGRAM MINI STORE</div>
            <div className="brand-name">shopbot<span>.</span></div>
          </div>
        </div>
        <div className="topbar-right">
          <span className={isTelegram ? "connection-pill connected" : "connection-pill preview"}>
            <i />
            {isTelegram ? "TELEGRAM" : "DEMO MODE"}
          </span>
          <div className="profile-avatar">{profile?.first_name?.slice(0, 1).toUpperCase() || "G"}</div>
        </div>
      </header>

      <main className="page-content">
        <section className="hero">
          <div className="hero-copy">
            <p className="eyebrow"><span /> МАГАЗИН ВНУТРИ TELEGRAM</p>
            <h1>Вещи, которые<br /><em>радуют каждый день.</em></h1>
            <p className="hero-description">
              Небольшие находки, полезные мелочи и приятные подарки.
              Выбирай спокойно — остальное мы упростили.
            </p>
          </div>
          <div className="hero-stamp">
            <span className="stamp-star">✳</span>
            <span>CURATED<br />FOR YOU</span>
            <small>№ 001 / SHOPBOT</small>
          </div>
        </section>

        {!isTelegram && (
          <div className="preview-banner">
            <span className="preview-icon">↗</span>
            <div>
              <strong>Это предварительный просмотр</strong>
              <p>Открой магазин в Telegram, чтобы оформить заказ и сохранить корзину.</p>
            </div>
            <span className="preview-tag">PREVIEW</span>
          </div>
        )}

        {error && <div className="error-banner" role="alert">{error}</div>}

        <nav className="store-nav" aria-label="Разделы магазина">
          <button className={view === "catalog" ? "nav-tab active" : "nav-tab"} onClick={() => setView("catalog")}>
            <span>01</span> Каталог
          </button>
          <button className={view === "cart" ? "nav-tab active" : "nav-tab"} onClick={() => setView("cart")}>
            <span>02</span> Корзина <b>{cartCount}</b>
          </button>
          <button className={view === "orders" ? "nav-tab active" : "nav-tab"} onClick={() => setView("orders")}>
            <span>03</span> Мои заказы
          </button>
        </nav>

        {view === "catalog" && (
          <section className="catalog-section">
            <div className="section-heading">
              <div>
                <p className="eyebrow">ВЫБИРАЙ СВОЁ</p>
                <h2>Каталог<span className="heading-dot">.</span></h2>
                <p className="section-subtitle">{products.length} позиций для хорошего дня</p>
              </div>
              <label className="search-field">
                <span>⌕</span>
                <input
                  aria-label="Поиск товаров"
                  placeholder="Найти что-то..."
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
                <kbd>/</kbd>
              </label>
            </div>

            <div className="category-row">
              {categories.map((category) => (
                <button
                  key={category}
                  className={activeCategory === category ? "category-chip selected" : "category-chip"}
                  onClick={() => setActiveCategory(category)}
                >
                  {category}
                </button>
              ))}
            </div>

            {loading ? (
              <div className="loading-state"><span className="loader" /> Загружаем витрину...</div>
            ) : visibleProducts.length ? (
              <div className="product-grid">
                {visibleProducts.map((product) => (
                  <ProductCard
                    key={product.id}
                    product={product}
                    onAdd={addToCart}
                    inCart={cart.items.find((item) => item.id === product.id)?.quantity ?? 0}
                  />
                ))}
              </div>
            ) : (
              <EmptyState
                icon="⌕"
                title="Ничего не нашлось"
                description="Попробуй изменить запрос или выбрать другую категорию."
                action={{ label: "Сбросить фильтры", onClick: () => { setSearch(""); setActiveCategory("Все"); } }}
              />
            )}
          </section>
        )}

        {view === "cart" && (
          <section className="cart-section">
            <div className="section-heading">
              <div>
                <p className="eyebrow">ПОРА ПРОВЕРИТЬ ВЫБОР</p>
                <h2>Корзина<span className="heading-dot">.</span></h2>
                <p className="section-subtitle">{cartCount} {cartCount === 1 ? "товар" : "товаров"} в корзине</p>
              </div>
              {cart.items.length > 0 && (
                <button className="text-button" onClick={clearCart}>Очистить корзину ↗</button>
              )}
            </div>

            {cart.items.length === 0 ? (
              <EmptyState
                icon="＋"
                title="Корзина пока пустая"
                description="Загляни в каталог — там уже есть кое-что интересное."
                action={{ label: "Перейти в каталог", onClick: () => setView("catalog") }}
              />
            ) : (
              <div className="cart-layout">
                <div className="cart-list">
                  {cart.items.map((item) => (
                    <article className="cart-item" key={item.id}>
                      <div className="cart-item-art">{categoryEmoji(products.find((product) => product.id === item.id)?.category ?? "")}</div>
                      <div className="cart-item-copy">
                        <strong>{item.name}</strong>
                        <span>{formatPrice(item.price_minor, CURRENCY)} за шт.</span>
                      </div>
                      <div className="quantity-control">
                        <button aria-label={`Уменьшить количество ${item.name}`} onClick={() => changeQuantity(item.id, -1)}>−</button>
                        <span>{item.quantity}</span>
                        <button aria-label={`Увеличить количество ${item.name}`} onClick={() => changeQuantity(item.id, 1)}>+</button>
                      </div>
                      <strong className="cart-item-total">{formatPrice(item.subtotal_minor, CURRENCY)}</strong>
                    </article>
                  ))}
                </div>

                <aside className="summary-card">
                  <p className="eyebrow">ВАШ ЗАКАЗ</p>
                  <div className="summary-line"><span>Товары</span><span>{formatPrice(total, CURRENCY)}</span></div>
                  <div className="summary-line muted"><span>Доставка</span><span>Согласуем отдельно</span></div>
                  <div className="summary-total"><span>Итого</span><strong>{formatPrice(total, CURRENCY)}</strong></div>
                  <p className="summary-note">Оплата и доставка согласуются с продавцом после отправки заявки.</p>

                  {isTelegram ? (
                    <form className="checkout-form" onSubmit={submitOrder}>
                      <label>
                        Имя
                        <input
                          required
                          autoComplete="name"
                          minLength={2}
                          maxLength={80}
                          value={checkout.customer_name}
                          onChange={(event) => setCheckout({ ...checkout, customer_name: event.target.value })}
                          placeholder="Как к вам обращаться?"
                        />
                      </label>
                      <label>
                        Телефон
                        <input
                          required
                          type="tel"
                          autoComplete="tel"
                          inputMode="tel"
                          minLength={5}
                          maxLength={40}
                          value={checkout.phone}
                          onChange={(event) => setCheckout({ ...checkout, phone: event.target.value })}
                          placeholder="+7 900 000-00-00"
                        />
                      </label>
                      <label>
                        Комментарий <span className="optional">необязательно</span>
                        <textarea
                          maxLength={500}
                          rows={3}
                          value={checkout.note}
                          onChange={(event) => setCheckout({ ...checkout, note: event.target.value })}
                          placeholder="Адрес или пожелания к заказу"
                        />
                      </label>
                      <button className="checkout-button" type="submit" disabled={submitting}>
                        {submitting ? "Отправляем..." : "Отправить заказ"} <span>↗</span>
                      </button>
                    </form>
                  ) : (
                    <div className="telegram-only">
                      <span>↗</span>
                      <strong>Открой магазин в Telegram</strong>
                      <p>Оформление заказа доступно внутри Telegram. Демо-корзина не сохраняется.</p>
                    </div>
                  )}
                </aside>
              </div>
            )}
          </section>
        )}

        {view === "orders" && (
          <section className="orders-section">
            <div className="section-heading">
              <div>
                <p className="eyebrow">ИСТОРИЯ ПОКУПОК</p>
                <h2>Мои заказы<span className="heading-dot">.</span></h2>
                <p className="section-subtitle">Все заявки собраны в одном месте</p>
              </div>
            </div>
            {!isTelegram ? (
              <EmptyState
                icon="↗"
                title="История появится в Telegram"
                description="Открой магазин внутри Telegram, чтобы видеть свои заказы."
                action={{ label: "Вернуться в каталог", onClick: () => setView("catalog") }}
              />
            ) : orders.length === 0 ? (
              <EmptyState
                icon="▤"
                title="Пока нет заказов"
                description="Когда отправишь первую заявку, она появится здесь."
                action={{ label: "Перейти в каталог", onClick: () => setView("catalog") }}
              />
            ) : (
              <div className="orders-list">
                {orders.map((order) => (
                  <article className="order-card" key={order.id}>
                    <div className="order-topline">
                      <strong>Заказ #{order.id}</strong>
                      <span className={`order-status status-${order.status}`}>{statusLabel(order.status)}</span>
                    </div>
                    <div className="order-items">
                      {order.items.map((item, index) => (
                        <div className="order-item-line" key={`${order.id}-${index}`}>
                          <span>{item.product_name} × {item.quantity}</span>
                          <span>{formatPrice(item.unit_price_minor * item.quantity, CURRENCY)}</span>
                        </div>
                      ))}
                    </div>
                    <div className="order-bottomline">
                      <span>{new Date(order.created_at).toLocaleDateString("ru-RU")}</span>
                      <strong>{formatPrice(order.total_minor, CURRENCY)}</strong>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}
      </main>

      <footer className="footer">
        <span>SHOPBOT<span className="footer-dot">.</span></span>
        <span>Покупки без лишних шагов</span>
        <span>© 2026</span>
      </footer>

      {toast && <div className="toast" role="status">{toast}</div>}
    </div>
  );
}

export default App;
