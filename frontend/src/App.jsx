import React, { useEffect, useMemo, useState } from 'react';
import AdminDashboard from './AdminDashboard.jsx';
import CustomerPortal from './CustomerPortal.jsx';
import GameCenter from './GameCenter.jsx';
import { ArrowRight, Search, ShoppingBag, Menu, X, Heart, Instagram, ChevronDown, ArrowLeft, Plus, Minus, Trash2 } from 'lucide-react';

const initialProducts = [
  { id: 1, name: 'Abaya Elegan', category: 'Abaya', price: 289000, tag: 'KOLEKSI PILIHAN', image: 'https://mohbymeera.com/cdn/shop/articles/The_Hidden_Cost_of_Relocation_No_One_Talks_About__2025_12_24T175711.webp?v=1766579543' },
  { id: 2, name: 'Kaftan Daily', category: 'Kaftan', price: 325000, tag: 'NEW ARRIVAL', image: 'https://amirahboutique.com/cdn/shop/files/210BF45C-7E9D-4068-83FE-3497B5A36359.jpg?v=1739832734' },
  { id: 3, name: 'Gamis Minimalis', category: 'Gamis', price: 259000, tag: 'BEST SELLER', image: 'https://levoilestores.com/cdn/shop/collections/AVu9pdmQRqD0DrlNkN8XGafC1OuyUZ0If0JOhPEp.jpg?v=1769328371' },
  { id: 4, name: 'Set Muslimah', category: 'Setelan Muslimah', price: 349000, tag: 'KOLEKSI PILIHAN', image: 'https://mersicosmetics.com/cdn/shop/articles/how-to-dress-modestly-and-fashionably-a-guide-for-muslim-women-689408.jpg?v=1730383226&width=1500' },
];
const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '');
const BANK_NAME = import.meta.env.VITE_BANK_NAME || '';
const BANK_ACCOUNT_NUMBER = import.meta.env.VITE_BANK_ACCOUNT_NUMBER || '';
const BANK_ACCOUNT_NAME = import.meta.env.VITE_BANK_ACCOUNT_NAME || '';
const QRIS_IMAGE_URL = import.meta.env.VITE_QRIS_IMAGE_URL || '';
const STORE_WHATSAPP = (import.meta.env.VITE_STORE_WHATSAPP || '').replace(/\D/g, '');

const money = (value) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(value);
const routeFromPath = () => {
  const path = window.location.pathname.replace(/\/$/, '') || '/';
  if (path.startsWith('/produk/')) return 'produk-' + path.split('/')[2];
  return ({ '/koleksi': 'koleksi', '/tentang-kami': 'tentang', '/kontak': 'kontak', '/keranjang': 'keranjang', '/checkout': 'checkout', '/admin': 'admin', '/lacak-pesanan': 'lacak', '/akun': 'akun', '/game-center': 'game' })[path] || 'beranda';
};

export default function App() {
  const [page, setPage] = useState(routeFromPath);
  const [catalog, setCatalog] = useState(initialProducts);
  const [cart, setCart] = useState(() => { try { return JSON.parse(localStorage.getItem('znb-cart') || '[]'); } catch { return []; } });
  const [category, setCategory] = useState('Semua');
  const [query, setQuery] = useState('');
  const [menuOpen, setMenuOpen] = useState(false);
  const [notice, setNotice] = useState('');
  const [customer, setCustomer] = useState({ name: '', phone: '', email: '', address: '', postalCode: '', notes: '' });
  const [shippingQuotes, setShippingQuotes] = useState([]);
  const [selectedShippingQuote, setSelectedShippingQuote] = useState('');
  const [loadingShipping, setLoadingShipping] = useState(false);
  const [shippingError, setShippingError] = useState('');
  const [paymentMethod, setPaymentMethod] = useState('cod');
  const [rewardCode, setRewardCode] = useState('');
  const [submittingOrder, setSubmittingOrder] = useState(false);
  const [completedOrder, setCompletedOrder] = useState(null);
  const [selectedSize, setSelectedSize] = useState('');
  const [selectedColor, setSelectedColor] = useState('');
  const [trackingForm, setTrackingForm] = useState({ orderNumber: new URLSearchParams(window.location.search).get('order_id') || '', phone: '' });
  const [trackingResult, setTrackingResult] = useState(null);
  const [trackingLoading, setTrackingLoading] = useState(false);
  const [trackingError, setTrackingError] = useState('');
  const [customerToken, setCustomerToken] = useState(() => localStorage.getItem('znb-customer-token') || '');
  const [member, setMember] = useState(() => { try { return JSON.parse(localStorage.getItem('znb-customer') || 'null'); } catch { return null; } });

  useEffect(() => {
    const onPopState = () => { setPage(routeFromPath()); setMenuOpen(false); window.scrollTo(0, 0); };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const navigate = (nextPage, id) => {
    const paths = { beranda: '/', koleksi: '/koleksi', tentang: '/tentang-kami', kontak: '/kontak', keranjang: '/keranjang', checkout: '/checkout', admin: '/admin', lacak: '/lacak-pesanan', akun: '/akun', game: '/game-center' };
    const destination = nextPage === 'produk' ? '/produk/' + id : (paths[nextPage] || '/');
    window.history.pushState({}, '', destination);
    setPage(nextPage === 'produk' ? 'produk-' + id : nextPage);
    if (nextPage === 'produk') { setSelectedSize(''); setSelectedColor(''); }
    setMenuOpen(false);
    window.scrollTo(0, 0);
  };

  useEffect(() => { localStorage.setItem("znb-cart", JSON.stringify(cart)); }, [cart]);
  useEffect(() => {
    if (!customerToken) return;
    fetch(API_BASE + '/api/customers/me', { headers: { Authorization: 'Bearer ' + customerToken } })
      .then(async response => { const data = await response.json().catch(() => ({})); if (!response.ok) throw new Error(data.detail || 'Sesi pelanggan tidak valid.'); return data; })
      .then(data => { setMember(data); localStorage.setItem('znb-customer', JSON.stringify(data)); })
      .catch(() => { setCustomerToken(''); setMember(null); localStorage.removeItem('znb-customer-token'); localStorage.removeItem('znb-customer'); });
  }, [customerToken]);
  useEffect(() => {
    if (!member) return;
    setCustomer(current => ({
      ...current,
      name: current.name || member.full_name || '',
      phone: current.phone || member.phone || '',
      email: current.email || member.email || '',
    }));
  }, [member]);
  const handleCustomerAuthenticated = (token, profile) => { setCustomerToken(token); setMember(profile); localStorage.setItem('znb-customer-token', token); localStorage.setItem('znb-customer', JSON.stringify(profile)); };
  const handleCustomerLogout = () => { setCustomerToken(''); setMember(null); localStorage.removeItem('znb-customer-token'); localStorage.removeItem('znb-customer'); navigate('beranda'); };
  useEffect(() => { fetch(API_BASE + '/api/products').then((response) => { if (!response.ok) throw new Error('API error'); return response.json(); }).then((items) => setCatalog(items.map((item) => ({ ...item, image: item.image_url || item.image || '' })))).catch(() => {}); }, []);


  const trackOrder = async (event) => {
    event.preventDefault();
    setTrackingLoading(true);
    setTrackingError('');
    setTrackingResult(null);
    try {
      const response = await fetch(API_BASE + '/api/orders/' + encodeURIComponent(trackingForm.orderNumber.trim()) + '/status?phone=' + encodeURIComponent(trackingForm.phone.trim()));
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Pesanan tidak ditemukan.');
      setTrackingResult(data);
      if (data.payment_status === 'paid') {
        localStorage.removeItem('znb-checkout-key');
        setCart([]);
      } else if (data.payment_status === 'failed') {
        localStorage.removeItem('znb-checkout-key');
      }
    } catch (error) {
      setTrackingError(error.message || 'Tidak dapat menghubungi server.');
    } finally {
      setTrackingLoading(false);
    }
  };

  const visibleProducts = useMemo(() => catalog.filter((product) =>
    (category === 'Semua' || product.category === category) &&
    product.name.toLowerCase().includes(query.toLowerCase())
  ), [catalog, category, query]);
  const addToCart = (product, variants = {}) => {
    const selectedVariant = product.variants?.find(v => v.is_active && v.size === (variants.size || '') && v.color === (variants.color || ''));
    const availableStock = product.variants?.some(v => v.is_active)
      ? (selectedVariant?.stock || 0)
      : Number(product.stock || 0);
    if (availableStock <= 0) {
      setNotice('Maaf, stok produk atau varian ini sedang habis.');
      window.setTimeout(() => setNotice(''), 2400);
      return;
    }
    const size = variants.size || '';
    const color = variants.color || '';
    setCart((current) => {
      const found = current.find((item) => item.id === product.id && (item.size || '') === size && (item.color || '') === color);
      return found
        ? current.map((item) => item.id === product.id && (item.size || '') === size && (item.color || '') === color ? { ...item, quantity: item.quantity + 1 } : item)
        : [...current, { ...product, size, color, quantity: 1 }];
    });
    setNotice(product.name + ' ditambahkan ke keranjang');
    window.setTimeout(() => setNotice(''), 2400);
  };
  const removeFromCart = (itemToRemove) => setCart((current) => current.filter((item) => !(item.id === itemToRemove.id && (item.size || '') === (itemToRemove.size || '') && (item.color || '') === (itemToRemove.color || ''))));
  const changeQuantity = (itemToChange, delta) => setCart((current) => current.map((item) => item.id === itemToChange.id && (item.size || '') === (itemToChange.size || '') && (item.color || '') === (itemToChange.color || '') ? { ...item, quantity: Math.max(1, Math.min(cartItemStock(item), item.quantity + delta)) } : item));
  const cartCount = cart.reduce((total, item) => total + item.quantity, 0);
  const cartItemPrice = (item) => item.variants?.find(v => v.is_active && v.size === item.size && v.color === item.color)?.price_override ?? item.price;
  const cartItemStock = (item) => item.variants?.find(v => v.is_active && v.size === item.size && v.color === item.color)?.stock ?? item.stock ?? 0;
  const cartTotal = cart.reduce((total, item) => total + cartItemPrice(item) * item.quantity, 0);
  const selectedShipping = shippingQuotes.find((quote) => quote.id === selectedShippingQuote) || null;
  const shippingCost = selectedShipping ? Number(selectedShipping.price) : 0;
  const requestShippingQuotes = async () => {
    if (!/^\d{5}$/.test(customer.postalCode)) { setShippingError('Masukkan kode pos tujuan 5 digit.'); return; }
    setLoadingShipping(true); setShippingError(''); setShippingQuotes([]); setSelectedShippingQuote('');
    try {
      const response = await fetch(API_BASE + '/api/shipping/quotes', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ destination_postal_code: customer.postalCode, payment_method: paymentMethod, items: cart.map(item => ({ product_id: Number(item.id), quantity: Number(item.quantity) })) }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Ongkos kirim belum dapat dihitung.');
      setShippingQuotes(data.quotes || []);
      if (!data.quotes?.length) setShippingError(paymentMethod === 'cod' ? 'Tidak ada layanan kurir COD untuk kode pos ini.' : 'Tidak ada layanan pengiriman untuk kode pos ini.');
    } catch (error) { setShippingError(error.message || 'Tidak dapat menghubungi layanan ongkir.'); }
    finally { setLoadingShipping(false); }
  };

  const ProductGrid = ({ compact = false }) => (
    <>
      <div className="product-grid">
        {(compact ? catalog.slice(0, 4) : visibleProducts).map((product) => (
          <article className="product-card" key={product.id}>
            <div className="product-image-wrap" onClick={() => navigate('produk', product.id)} role="button" tabIndex={0} onKeyDown={(event) => { if (event.key === 'Enter') navigate('produk', product.id); }}><img src={product.image} alt={product.name} /><span className="product-tag">{product.tag}</span><button className="favorite" aria-label="Simpan produk" onClick={(event) => event.stopPropagation()}><Heart size={17} /></button><button className="quick-add" disabled={product.variants?.some(v => v.is_active) ? !product.variants.some(v => v.is_active && v.stock > 0) : Number(product.stock || 0) <= 0} onClick={(event) => { event.stopPropagation(); if (product.sizes || product.colors || product.variants?.some(v => v.is_active)) { navigate('produk', product.id); } else { addToCart(product); } }}>{(product.variants?.some(v => v.is_active) ? product.variants.some(v => v.is_active && v.stock > 0) : Number(product.stock || 0) > 0) ? '+ TAMBAH KE KERANJANG' : 'STOK HABIS'}</button></div>
            <div className="product-info"><div><p className="product-category">{product.category}</p><button className="product-name-link" onClick={() => navigate('produk', product.id)}>{product.name}</button></div><strong>{money(product.price)}</strong></div>
          </article>
        ))}
      </div>
      {!compact && visibleProducts.length === 0 && <p className="empty-state">Produk tidak ditemukan. Coba kata kunci lain.</p>}
    </>
  );

  return (
    <div className="site-shell">
      <div className="announcement">WELCOME TO ZNB GALLERY · DISCOVER YOUR EVERYDAY STYLE</div>
      <header className="header">
        <button className="icon-button mobile-menu" aria-label="Buka menu" onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? <X /> : <Menu />}</button>
        <button className="wordmark wordmark-button" onClick={() => navigate('beranda')}><span>ZNB</span><small>GALLERY</small></button>
        <nav className={menuOpen ? 'nav nav-open' : 'nav'}>
          <button className={page === 'koleksi' ? 'nav-active' : ''} onClick={() => navigate('koleksi')}>Koleksi</button>
          <button className={page === 'tentang' ? 'nav-active' : ''} onClick={() => navigate('tentang')}>Tentang Kami</button>
          <button className={page === 'kontak' ? 'nav-active' : ''} onClick={() => navigate('kontak')}>Kontak</button>
        </nav>
        <div className="header-actions">
          <label className="search-box"><Search size={17} /><input value={query} onChange={(event) => { setQuery(event.target.value); if (page !== 'koleksi') navigate('koleksi'); }} placeholder="Cari produk..." /></label>
          <button className="cart-button" onClick={() => navigate('akun')} aria-label="Akun pelanggan"><span>{member ? member.username : 'Akun'}</span></button>
          <button className="cart-button" onClick={() => navigate('game')} aria-label="Game Center"><span>Game Center</span></button>
          <button className="cart-button" onClick={() => navigate('keranjang')} aria-label="Keranjang belanja"><ShoppingBag size={19} /><span>Keranjang</span><b>{cartCount}</b></button>
        </div>
      </header>

      <main key={page}>
        {page === 'admin' && <AdminDashboard />}
        {page === 'akun' && <CustomerPortal token={customerToken} customer={member} onAuthenticated={handleCustomerAuthenticated} onLogout={handleCustomerLogout} />}
        {page === 'game' && <GameCenter token={customerToken} onLogin={() => navigate('akun')} />}
        {page === 'beranda' && <>
          <section className="hero"><img className="hero-image" src="https://mohbymeera.com/cdn/shop/articles/The_Hidden_Cost_of_Relocation_No_One_Talks_About__2025_12_24T175711.webp?v=1766579543" alt="Koleksi fashion ZNB Gallery" /><div className="hero-shade" /><div className="hero-copy"><p className="eyebrow light">CURATED FOR YOUR EVERYDAY</p><h1>Wear your<br /><em>own story.</em></h1><p className="hero-description">Pilihan gaya yang terasa personal. Temukan koleksi favoritmu bersama ZNB Gallery.</p><button className="light-cta" onClick={() => navigate('koleksi')}>JELAJAHI KOLEKSI <ArrowRight size={17} /></button></div><div className="hero-index">01 <span /> 04</div></section>
          <section className="intro"><p className="eyebrow">THE ZNB EDIT</p><h2>Style that feels<br /><em>like you.</em></h2><p>Kami percaya gaya terbaik adalah gaya yang membuatmu nyaman menjadi diri sendiri. Temukan pilihan fashion untuk menemani setiap cerita.</p></section>
          <section className="collection section-wrap"><div className="section-heading"><div><p className="eyebrow">PICK YOUR FAVORITE</p><h2>Our Collection<span>.</span></h2></div><button className="text-link" onClick={() => navigate('koleksi')}>LIHAT SEMUA <ArrowRight size={16} /></button></div><ProductGrid compact /></section>
          <section className="editorial"><div className="editorial-image"><img src="https://levoilestores.com/cdn/shop/collections/AVu9pdmQRqD0DrlNkN8XGafC1OuyUZ0If0JOhPEp.jpg?v=1769328371" alt="Inspirasi gaya ZNB Gallery" /></div><div className="editorial-copy"><p className="eyebrow light">A LITTLE NOTE FROM US</p><h2>Everyday pieces.<br /><em>Endless stories.</em></h2><p>Kurasi pilihan untuk menemani langkahmu, dari hari yang sederhana hingga momen yang istimewa.</p><button className="light-cta" onClick={() => navigate('koleksi')}>TEMUKAN GAYAMU <ArrowRight size={17} /></button></div></section>
        </>}

        {page === 'koleksi' && <section className="page-content section-wrap"><button className="back-link" onClick={() => navigate('beranda')}><ArrowLeft size={15} /> KEMBALI KE BERANDA</button><p className="eyebrow">PICK YOUR FAVORITE</p><h1 className="page-title">Our Collection<span>.</span></h1><p className="page-lead">Temukan koleksi pilihan untuk melengkapi gaya sehari-harimu.</p><div className="filters">{['Semua', 'Abaya', 'Kaftan', 'Gamis', 'Setelan Muslimah', 'Hijab', 'Mukena'].map((item) => <button key={item} className={category === item ? 'filter active' : 'filter'} onClick={() => setCategory(item)}>{item}</button>)}<button className="sort-button">Terbaru <ChevronDown size={15} /></button></div><ProductGrid /></section>}


        {page.startsWith('produk-') && (() => { const product = catalog.find((item) => item.id === Number(page.split('-')[1])); return product ? <section className="product-detail section-wrap"><button className="back-link" onClick={() => navigate('koleksi')}><ArrowLeft size={15} /> KEMBALI KE KOLEKSI</button><div className="product-detail-layout"><img src={product.image} alt={product.name} /><div className="product-detail-copy"><p className="eyebrow">{product.tag}</p><p className="product-category">{product.category}</p><h1 className="page-title">{product.name}</h1><strong className="detail-price">{money(product.variants?.find(v => v.is_active && v.size === selectedSize && v.color === selectedColor)?.price_override ?? product.price)}</strong><p className="page-lead">Pilihan fashion ZNB Gallery untuk melengkapi gaya sehari-hari.</p>
            {(product.variants?.some(v => v.is_active) || product.sizes) && <label className="variant-field">Ukuran<select value={selectedSize} onChange={(event) => { setSelectedSize(event.target.value); setSelectedColor(''); }}><option value="">Pilih ukuran</option>{(product.variants?.some(v => v.is_active) ? [...new Set(product.variants.filter(v => v.is_active).map(v => v.size))] : product.sizes.split(',').map(v => v.trim()).filter(Boolean)).map(value => <option key={value} value={value}>{value}</option>)}</select></label>}
            {(product.variants?.some(v => v.is_active) || product.colors) && <label className="variant-field">Warna<select value={selectedColor} onChange={(event) => setSelectedColor(event.target.value)}><option value="">Pilih warna</option>{(product.variants?.some(v => v.is_active) ? [...new Set(product.variants.filter(v => v.is_active && (!selectedSize || v.size === selectedSize)).map(v => v.color))] : product.colors.split(',').map(v => v.trim()).filter(Boolean)).map(value => <option key={value} value={value}>{value}</option>)}</select></label>}
            {product.variants?.some(v => v.is_active) && selectedSize && selectedColor && <p className="detail-note">Stok tersedia: {product.variants.find(v => v.is_active && v.size === selectedSize && v.color === selectedColor)?.stock ?? 0}</p>}
            <button className="dark-cta" onClick={() => { if ((product.variants?.some(v => v.is_active) && (!selectedSize || !selectedColor || !(product.variants.find(v => v.is_active && v.size === selectedSize && v.color === selectedColor)?.stock > 0))) || (!product.variants?.some(v => v.is_active) && (Number(product.stock || 0) <= 0 || (product.sizes && !selectedSize) || (product.colors && !selectedColor)))) { setNotice(Number(product.stock || 0) <= 0 && !product.variants?.some(v => v.is_active) ? 'Stok produk sedang habis.' : 'Pilih ukuran dan warna yang tersedia terlebih dahulu.'); return; } addToCart(product, { size: selectedSize, color: selectedColor }); setSelectedSize(''); setSelectedColor(''); navigate('keranjang'); }}>TAMBAH KE KERANJANG <ShoppingBag size={16} /></button><p className="detail-note">Foto dan informasi produk pada tahap ini masih berupa contoh demo.</p></div></div></section> : <section className="section-wrap"><h1>Produk tidak ditemukan</h1><button className="dark-cta" onClick={() => navigate('koleksi')}>LIHAT KOLEKSI</button></section>; })()}

        {page === 'checkout' && <section className="checkout-page section-wrap">
          <button className="back-link" onClick={() => navigate('keranjang')}><ArrowLeft size={15} /> KEMBALI KE KERANJANG</button>
          <p className="eyebrow">ALMOST YOURS</p><h1 className="page-title">Checkout<span>.</span></h1>
          {completedOrder ? <div className="empty-cart">
            <h2>Pesanan berhasil dibuat</h2>
            <p>Nomor pesanan: <strong>{completedOrder.order_number}</strong></p>
            <p>Subtotal: <strong>{money(completedOrder.subtotal)}</strong></p>
            {completedOrder.discount_amount > 0 && <p>Diskon reward: <strong>-{money(completedOrder.discount_amount)}</strong></p>}
            <p>Ongkos kirim: <strong>{money(completedOrder.shipping_cost)}</strong></p>
            <p>Total: <strong>{money(completedOrder.total)}</strong></p>
            <p>Metode pembayaran: <strong>{completedOrder.payment_method === 'cod' ? 'Bayar di tempat (COD)' : completedOrder.payment_method === 'midtrans_snap' ? 'Midtrans online' : completedOrder.payment_method === 'qris_manual' ? 'QRIS manual' : 'Transfer bank manual'}</strong></p>
            {completedOrder.payment_method === 'manual_transfer' && (BANK_NAME && BANK_ACCOUNT_NUMBER && BANK_ACCOUNT_NAME ? <div className="agent-panel" style={{ margin: '20px 0', textAlign: 'left' }}><h3>Instruksi transfer bank</h3><p>Bank: <strong>{BANK_NAME}</strong></p><p>Nomor rekening: <strong>{BANK_ACCOUNT_NUMBER}</strong></p><p>Atas nama: <strong>{BANK_ACCOUNT_NAME}</strong></p><button type="button" onClick={() => navigator.clipboard?.writeText(BANK_ACCOUNT_NUMBER)}>SALIN NOMOR REKENING</button><p className="detail-note">Transfer sesuai total pesanan dan kirim bukti pembayaran ke admin untuk verifikasi.</p></div> : <p className="detail-note">Instruksi rekening akan dikirim oleh tim ZNB Gallery melalui WhatsApp.</p>)}
            {completedOrder.payment_method === 'qris_manual' && (QRIS_IMAGE_URL ? <div className="agent-panel" style={{ margin: '20px 0' }}><h3>Scan QRIS ZNB Gallery</h3><img src={QRIS_IMAGE_URL} alt="QRIS pembayaran ZNB Gallery" style={{ width: 'min(100%, 320px)', height: 'auto', margin: '12px auto', display: 'block' }} /><p className="detail-note">Bayar sesuai total pesanan, lalu kirim bukti pembayaran untuk verifikasi admin.</p></div> : <p className="detail-note">QRIS akan dikirim oleh tim ZNB Gallery melalui WhatsApp.</p>)}
            {STORE_WHATSAPP && <a className="dark-cta" href={'https://wa.me/' + STORE_WHATSAPP + '?text=' + encodeURIComponent('Halo ZNB Gallery, saya ingin konfirmasi pesanan ' + completedOrder.order_number + '.') } target="_blank" rel="noreferrer">KONFIRMASI VIA WHATSAPP</a>}
            <p>Status: Menunggu konfirmasi toko. Pesanan baru diproses setelah pembayaran diverifikasi atau COD dikonfirmasi.</p>
            <button className="dark-cta" onClick={() => { setCompletedOrder(null); setCustomer({ name: '', phone: '', email: '', address: '', postalCode: '', notes: '' }); navigate('koleksi'); }}>LANJUT BELANJA <ArrowRight size={16} /></button>
          </div> : cart.length === 0 ? <div className="empty-cart"><h2>Keranjang masih kosong</h2><button className="dark-cta" onClick={() => navigate('koleksi')}>MULAI BELANJA</button></div> : <div className="checkout-layout">
            <form className="checkout-form" onSubmit={async (event) => {
              event.preventDefault();
              if (submittingOrder) return;
              setSubmittingOrder(true);
              setNotice('');
              let checkoutKey = localStorage.getItem('znb-checkout-key');
              if (!checkoutKey) {
                checkoutKey = window.crypto?.randomUUID?.() || ('znb-' + Date.now() + '-' + Math.random().toString(36).slice(2));
                localStorage.setItem('znb-checkout-key', checkoutKey);
              }
              try {
                const response = await fetch(API_BASE + '/api/orders', {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json', ...(customerToken ? { Authorization: 'Bearer ' + customerToken } : {}) },
                  body: JSON.stringify({
                    customer_name: customer.name.trim(),
                    customer_phone: customer.phone.trim(),
                    customer_email: customer.email.trim() || null,
                    shipping_address: customer.address.trim(),
                    customer_notes: customer.notes.trim() || null,
                    payment_method: paymentMethod,
                    shipping_quote_id: selectedShippingQuote || null,
                    destination_postal_code: customer.postalCode || null,
                    reward_code: rewardCode.trim() || null,
                    idempotency_key: checkoutKey,
                    items: cart.map((item) => ({ product_id: Number(item.id), quantity: Number(item.quantity), size: item.size || null, color: item.color || null }))
                  })
                });
                const data = await response.json().catch(() => ({}));
                if (!response.ok) throw new Error(data.detail || 'Pesanan belum dapat diproses. Silakan coba kembali.');
                if (paymentMethod === 'midtrans_snap') {
                  const paymentResponse = await fetch(API_BASE + '/api/payments/midtrans/' + encodeURIComponent(data.order_number) + '/snap', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json', ...(customerToken ? { Authorization: 'Bearer ' + customerToken } : {}) },
                    body: JSON.stringify({ phone: customer.phone.trim() }),
                  });
                  const payment = await paymentResponse.json().catch(() => ({}));
                  if (!paymentResponse.ok) throw new Error(payment.detail || 'Sesi pembayaran belum dapat dibuat. Pesanan tersimpan dan dapat dicoba kembali.');
                  window.location.assign(payment.redirect_url);
                  return;
                }
                setCompletedOrder(data);
                localStorage.removeItem('znb-checkout-key');
                setCart([]);
                window.scrollTo(0, 0);
              } catch (error) {
                setNotice(error.message || 'Koneksi ke server gagal. Periksa koneksi dan coba lagi.');
              } finally {
                setSubmittingOrder(false);
              }
            }}>
              <h2>Informasi penerima</h2>
              <label>Nama lengkap<input required minLength="2" maxLength="160" value={customer.name} onChange={(event) => setCustomer({ ...customer, name: event.target.value })} placeholder="Nama penerima" /></label>
              <label>Nomor WhatsApp<input required type="tel" minLength="8" maxLength="30" value={customer.phone} onChange={(event) => setCustomer({ ...customer, phone: event.target.value })} placeholder="08xxxxxxxxxx" /></label>
              <label>Email (opsional)<input type="email" value={customer.email} onChange={(event) => setCustomer({ ...customer, email: event.target.value })} placeholder="nama@email.com" /></label>
              <label>Alamat lengkap<textarea required minLength="10" rows="4" value={customer.address} onChange={(event) => setCustomer({ ...customer, address: event.target.value })} placeholder="Jalan, nomor rumah, kecamatan, kota, provinsi" /></label>
              <label>Kode pos tujuan<input required inputMode="numeric" pattern="[0-9]{5}" minLength="5" maxLength="5" value={customer.postalCode} onChange={(event) => { setCustomer({ ...customer, postalCode: event.target.value.replace(/\D/g, '').slice(0, 5) }); setShippingQuotes([]); setSelectedShippingQuote(''); }} placeholder="Contoh: 40553" /></label>
              <button className="dark-cta" type="button" disabled={loadingShipping || cart.length === 0} onClick={requestShippingQuotes}>{loadingShipping ? "MENGHITUNG ONGKIR..." : "CEK ONGKOS KIRIM"}</button>
              {shippingError && <p className="tracking-error" role="alert">{shippingError}</p>}
              {shippingQuotes.length > 0 && <div className="shipping-options"><b>Pilih layanan pengiriman</b>{shippingQuotes.map(quote => <label key={quote.id} className="shipping-option"><input type="radio" name="shippingQuote" checked={selectedShippingQuote === quote.id} onChange={() => setSelectedShippingQuote(quote.id)} /><span><strong>{quote.courier_name} · {quote.service_name}</strong><small>{quote.duration || "Estimasi mengikuti kurir"}</small></span><b>{money(quote.price)}</b></label>)}</div>}
              <label>Catatan pesanan (opsional)<textarea rows="2" value={customer.notes} onChange={(event) => setCustomer({ ...customer, notes: event.target.value })} placeholder="Catatan tambahan" /></label>
              <label>Kode reward / kupon (opsional)<input maxLength="40" value={rewardCode} onChange={(event) => setRewardCode(event.target.value.toUpperCase())} placeholder="Contoh: ZNB-AB12CD34" /></label>
              <label>Metode pembayaran<select value={paymentMethod} onChange={(event) => { setPaymentMethod(event.target.value); setShippingQuotes([]); setSelectedShippingQuote(""); setShippingError(""); }}><option value="cod">Bayar di tempat (COD)</option><option value="manual_transfer">Transfer bank (konfirmasi manual)</option><option value="qris_manual">QRIS manual (konfirmasi manual)</option><option value="midtrans_snap">Pembayaran online: QRIS, transfer bank, e-wallet</option></select></label>
              <button className="dark-cta" type="submit" disabled={submittingOrder}>{submittingOrder ? 'MEMPROSES PESANAN...' : 'BUAT PESANAN'} <ArrowRight size={15} /></button>
              <p className="detail-note">Ongkir dihitung berdasarkan kode pos dan layanan kurir yang tersedia. Pembayaran online akan diarahkan ke Midtrans apabila akun merchant sudah dikonfigurasi.</p>
            </form>
            <aside className="cart-total"><h2>Ringkasan Pesanan</h2>{cart.map((item) => <p key={item.id}><span>{item.name}{item.size ? ' · ' + item.size : ''}{item.color ? ' · ' + item.color : ''} × {item.quantity}</span><b>{money(cartItemPrice(item) * item.quantity)}</b></p>)}<p><span>Ongkos kirim</span><b>{selectedShipping ? money(shippingCost) : "Belum dipilih"}</b></p><p className="total-line"><span>Total pesanan</span><strong>{money(cartTotal + shippingCost)}</strong></p><small>{selectedShipping ? "Pilihan: " + selectedShipping.courier_name + " · " + selectedShipping.service_name : "Pilih kode pos dan cek ongkos kirim sebelum membuat pesanan."}</small></aside>
          </div>}
        </section>}


        {page === 'lacak' && <section className="tracking-page section-wrap">
          <button className="back-link" onClick={() => navigate('beranda')}><ArrowLeft size={15} /> KEMBALI KE BERANDA</button>
          <p className="eyebrow">ORDER INFORMATION</p><h1 className="page-title">Lacak Pesanan<span>.</span></h1>
          <p className="page-lead">Masukkan nomor pesanan dan nomor WhatsApp yang digunakan saat checkout untuk melihat perkembangan pesanan.</p>
          <form className="tracking-form" onSubmit={trackOrder}>
            <label>Nomor pesanan<input required value={trackingForm.orderNumber} onChange={(event) => setTrackingForm({ ...trackingForm, orderNumber: event.target.value })} placeholder="ZNB-YYYYMMDD-XXXXXX" /></label>
            <label>Nomor WhatsApp<input required type="tel" minLength="8" value={trackingForm.phone} onChange={(event) => setTrackingForm({ ...trackingForm, phone: event.target.value })} placeholder="08xxxxxxxxxx" /></label>
            <button className="dark-cta" type="submit" disabled={trackingLoading}>{trackingLoading ? 'MEMERIKSA...' : 'CEK PESANAN'}</button>
          </form>
          {trackingError && <p className="tracking-error" role="alert">{trackingError}</p>}
          {trackingResult && <div className="tracking-result">
            <h2>{trackingResult.order_number}</h2>
            <p>Status pesanan: <strong>{trackingResult.order_status}</strong></p>
            <p>Status pembayaran: <strong>{trackingResult.payment_status}</strong></p>
            <p>Metode pembayaran: <strong>{trackingResult.payment_method === 'cod' ? 'COD' : trackingResult.payment_method === 'midtrans_snap' ? 'Midtrans online' : trackingResult.payment_method === 'qris_manual' ? 'QRIS manual' : 'Transfer bank manual'}</strong></p>
            <p>Subtotal: <strong>{money(trackingResult.subtotal)}</strong></p>
            {trackingResult.discount_amount > 0 && <p>Diskon reward: <strong>-{money(trackingResult.discount_amount)}</strong></p>}
            <p>Ongkos kirim saat checkout: <strong>{money(trackingResult.shipping_cost)}</strong></p>
            {trackingResult.actual_shipping_cost != null && <p>Ongkos kirim aktual kurir: <strong>{money(trackingResult.actual_shipping_cost)}</strong></p>}
            <p>Total: <strong>{money(trackingResult.total)}</strong></p>
            <p>Ekspedisi: <strong>{trackingResult.shipping_courier || 'Belum ditentukan'} {trackingResult.shipping_service || ''}</strong></p>
            <p>Status pengiriman: <strong>{trackingResult.shipping_status || 'Menunggu diproses'}</strong></p>
            <p>Nomor resi: <strong>{trackingResult.tracking_number || 'Belum tersedia'}</strong></p>
          </div>}
        </section>}

        {page === 'tentang' && <section className="about-page"><div className="about-image"><img src="https://mersicosmetics.com/cdn/shop/articles/how-to-dress-modestly-and-fashionably-a-guide-for-muslim-women-689408.jpg?v=1730383226&width=1500" alt="Fashion ZNB Gallery" /></div><div className="about-copy"><button className="back-link" onClick={() => navigate('beranda')}><ArrowLeft size={15} /> KEMBALI KE BERANDA</button><p className="eyebrow">THE STORY OF ZNB</p><h1 className="page-title">Style that feels<br /><em>like you.</em></h1><p>ZNB Gallery hadir untuk menemani cerita dan aktivitas sehari-hari melalui pilihan fashion yang personal, nyaman, dan mudah dipadukan.</p><p>Kami percaya setiap orang memiliki karakter dan cerita tersendiri. Karena itu, setiap pilihan gaya adalah kesempatan untuk mengekspresikan diri.</p><button className="dark-cta" onClick={() => navigate('koleksi')}>JELAJAHI KOLEKSI <ArrowRight size={16} /></button></div></section>}

        {page === 'kontak' && <section className="contact-page"><button className="back-link" onClick={() => navigate('beranda')}><ArrowLeft size={15} /> KEMBALI KE BERANDA</button><p className="eyebrow">WE WOULD LOVE TO HEAR FROM YOU</p><h1 className="page-title">Let's stay<br /><em>connected.</em></h1><p className="page-lead">Punya pertanyaan tentang produk, pemesanan, atau kolaborasi? Hubungi tim ZNB Gallery melalui kanal berikut.</p><div className="contact-card"><Instagram size={25} /><div><b>Instagram</b><span>Ikuti kabar dan koleksi terbaru ZNB Gallery</span><a href="https://instagram.com/" target="_blank" rel="noreferrer">Kunjungi Instagram <ArrowRight size={14} /></a></div></div><div className="contact-card"><ShoppingBag size={25} /><div><b>Layanan pelanggan</b><span>Informasi pemesanan dan ketersediaan produk</span><p>Kontak WhatsApp akan ditambahkan setelah nomor resmi toko dikonfirmasi.</p></div></div></section>}

        {page === 'keranjang' && <section className="cart-page section-wrap"><button className="back-link" onClick={() => navigate('koleksi')}><ArrowLeft size={15} /> LANJUT BELANJA</button><p className="eyebrow">YOUR SELECTED PIECES</p><h1 className="page-title">Shopping Bag<span>.</span></h1>{cart.length === 0 ? <div className="empty-cart"><ShoppingBag size={38} /><h2>Keranjangmu masih kosong</h2><p>Temukan produk favoritmu dan tambahkan ke keranjang.</p><button className="dark-cta" onClick={() => navigate('koleksi')}>MULAI BELANJA <ArrowRight size={16} /></button></div> : <div className="cart-layout"><div className="cart-items">{cart.map((item) => <article className="cart-item" key={item.id + '-' + (item.size || '') + '-' + (item.color || '')}><img src={item.image} alt={item.name} /><div className="cart-item-info"><small>{item.category}{item.size ? ' · Ukuran ' + item.size : ''}{item.color ? ' · ' + item.color : ''}</small><b>{item.name}</b><strong>{money(cartItemPrice(item) * item.quantity)}</strong><div className="quantity-control"><button aria-label="Kurangi jumlah" onClick={() => changeQuantity(item, -1)}><Minus size={13} /></button><span>{item.quantity}</span><button aria-label="Tambah jumlah" disabled={item.quantity >= cartItemStock(item)} onClick={() => changeQuantity(item, 1)}><Plus size={13} /></button></div><button onClick={() => removeFromCart(item)}><Trash2 size={14} /> Hapus</button></div></article>)}</div><aside className="cart-total"><h2>Ringkasan Pesanan</h2><p><span>{cartCount} produk</span><b>{money(cartTotal)}</b></p><p className="total-line"><span>Total sementara</span><strong>{money(cartTotal)}</strong></p><button onClick={() => navigate('checkout')}>LANJUT CHECKOUT <ArrowRight size={15} /></button><small>Biaya pengiriman dihitung pada tahap checkout.</small></aside></div>}</section>}
      </main>

      <footer className="footer"><button className="wordmark footer-mark" onClick={() => navigate('beranda')}><span>ZNB</span><small>GALLERY</small></button><p>Wear your own story.</p><small>© {new Date().getFullYear()} ZNB Gallery. All rights reserved.</small><button className="admin-footer-link" onClick={() => navigate('lacak')}>Lacak pesanan</button><button className="admin-footer-link" onClick={() => navigate('admin')}>Admin toko</button></footer>
      {notice && <div className="toast" role="status">{notice}</div>}
    </div>
  );
}
