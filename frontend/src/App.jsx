import React, { useEffect, useMemo, useState } from 'react';
import AdminDashboard from './AdminDashboard.jsx';
import { ArrowRight, Search, ShoppingBag, Menu, X, Heart, Instagram, ChevronDown, ArrowLeft, Plus, Minus, Trash2 } from 'lucide-react';

const initialProducts = [
  { id: 1, name: 'Abaya Elegan', category: 'Abaya', price: 289000, tag: 'KOLEKSI PILIHAN', image: 'https://images.unsplash.com/photo-1583391733958-6c78276477e3?auto=format&fit=crop&w=900&q=85' },
  { id: 2, name: 'Kaftan Daily', category: 'Kaftan', price: 325000, tag: 'NEW ARRIVAL', image: 'https://images.unsplash.com/photo-1590736969955-71cc94901144?auto=format&fit=crop&w=900&q=85' },
  { id: 3, name: 'Gamis Minimalis', category: 'Gamis', price: 259000, tag: 'BEST SELLER', image: 'https://images.unsplash.com/photo-1610030469983-98e550d6193c?auto=format&fit=crop&w=900&q=85' },
  { id: 4, name: 'Set Muslimah', category: 'Setelan Muslimah', price: 349000, tag: 'KOLEKSI PILIHAN', image: 'https://images.unsplash.com/photo-1603217192097-13c306522271?auto=format&fit=crop&w=900&q=85' },
];
const money = (value) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(value);
const routeFromPath = () => {
  const path = window.location.pathname.replace(/\/$/, '') || '/';
  if (path.startsWith('/produk/')) return 'produk-' + path.split('/')[2];
  return ({ '/koleksi': 'koleksi', '/tentang-kami': 'tentang', '/kontak': 'kontak', '/keranjang': 'keranjang', '/checkout': 'checkout', '/admin': 'admin' })[path] || 'beranda';
};

export default function App() {
  const [page, setPage] = useState(routeFromPath);
  const [catalog, setCatalog] = useState(() => { try { return JSON.parse(localStorage.getItem('znb-products') || 'null') || initialProducts; } catch { return initialProducts; } });
  const [cart, setCart] = useState(() => { try { return JSON.parse(localStorage.getItem('znb-cart') || '[]'); } catch { return []; } });
  const [category, setCategory] = useState('Semua');
  const [query, setQuery] = useState('');
  const [menuOpen, setMenuOpen] = useState(false);
  const [notice, setNotice] = useState('');
  const [customer, setCustomer] = useState({ name: '', phone: '', email: '', address: '', notes: '' });

  useEffect(() => {
    const onPopState = () => { setPage(routeFromPath()); setMenuOpen(false); window.scrollTo(0, 0); };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const navigate = (nextPage, id) => {
    const paths = { beranda: '/', koleksi: '/koleksi', tentang: '/tentang-kami', kontak: '/kontak', keranjang: '/keranjang', checkout: '/checkout', admin: '/admin' };
    const destination = nextPage === 'produk' ? '/produk/' + id : (paths[nextPage] || '/');
    window.history.pushState({}, '', destination);
    setPage(nextPage === 'produk' ? 'produk-' + id : nextPage);
    setMenuOpen(false);
    window.scrollTo(0, 0);
  };

  useEffect(() => { localStorage.setItem("znb-cart", JSON.stringify(cart)); }, [cart]);
  useEffect(() => { localStorage.setItem('znb-products', JSON.stringify(catalog)); }, [catalog]);

  const visibleProducts = useMemo(() => catalog.filter((product) =>
    (category === 'Semua' || product.category === category) &&
    product.name.toLowerCase().includes(query.toLowerCase())
  ), [catalog, category, query]);
  const addToCart = (product) => {
    setCart((current) => { const found = current.find((item) => item.id === product.id); return found ? current.map((item) => item.id === product.id ? { ...item, quantity: item.quantity + 1 } : item) : [...current, { ...product, quantity: 1 }]; });
    setNotice(product.name + ' ditambahkan ke keranjang');
    window.setTimeout(() => setNotice(''), 2400);
  };
  const removeFromCart = (id) => setCart((current) => current.filter((item) => item.id !== id));
  const changeQuantity = (id, delta) => setCart((current) => current.map((item) => item.id === id ? { ...item, quantity: Math.max(1, item.quantity + delta) } : item));
  const cartCount = cart.reduce((total, item) => total + item.quantity, 0);
  const cartTotal = cart.reduce((total, item) => total + item.price * item.quantity, 0);

  const ProductGrid = ({ compact = false }) => (
    <>
      <div className="product-grid">
        {(compact ? catalog.slice(0, 4) : visibleProducts).map((product) => (
          <article className="product-card" key={product.id}>
            <div className="product-image-wrap" onClick={() => navigate('produk', product.id)} role="button" tabIndex={0} onKeyDown={(event) => { if (event.key === 'Enter') navigate('produk', product.id); }}><img src={product.image} alt={product.name} /><span className="product-tag">{product.tag}</span><button className="favorite" aria-label="Simpan produk" onClick={(event) => event.stopPropagation()}><Heart size={17} /></button><button className="quick-add" onClick={(event) => { event.stopPropagation(); addToCart(product); }}>+ TAMBAH KE KERANJANG</button></div>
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
          <button className="cart-button" onClick={() => navigate('keranjang')} aria-label="Keranjang belanja"><ShoppingBag size={19} /><span>Keranjang</span><b>{cartCount}</b></button>
        </div>
      </header>

      <main key={page}>
        {page === 'admin' && <AdminDashboard />}
        {page === 'beranda' && <>
          <section className="hero"><img className="hero-image" src="https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=2000&q=90" alt="Koleksi fashion ZNB Gallery" /><div className="hero-shade" /><div className="hero-copy"><p className="eyebrow light">CURATED FOR YOUR EVERYDAY</p><h1>Wear your<br /><em>own story.</em></h1><p className="hero-description">Pilihan gaya yang terasa personal. Temukan koleksi favoritmu bersama ZNB Gallery.</p><button className="light-cta" onClick={() => navigate('koleksi')}>JELAJAHI KOLEKSI <ArrowRight size={17} /></button></div><div className="hero-index">01 <span /> 04</div></section>
          <section className="intro"><p className="eyebrow">THE ZNB EDIT</p><h2>Style that feels<br /><em>like you.</em></h2><p>Kami percaya gaya terbaik adalah gaya yang membuatmu nyaman menjadi diri sendiri. Temukan pilihan fashion untuk menemani setiap cerita.</p></section>
          <section className="collection section-wrap"><div className="section-heading"><div><p className="eyebrow">PICK YOUR FAVORITE</p><h2>Our Collection<span>.</span></h2></div><button className="text-link" onClick={() => navigate('koleksi')}>LIHAT SEMUA <ArrowRight size={16} /></button></div><ProductGrid compact /></section>
          <section className="editorial"><div className="editorial-image"><img src="https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=1200&q=85" alt="Inspirasi gaya ZNB Gallery" /></div><div className="editorial-copy"><p className="eyebrow light">A LITTLE NOTE FROM US</p><h2>Everyday pieces.<br /><em>Endless stories.</em></h2><p>Kurasi pilihan untuk menemani langkahmu, dari hari yang sederhana hingga momen yang istimewa.</p><button className="light-cta" onClick={() => navigate('koleksi')}>TEMUKAN GAYAMU <ArrowRight size={17} /></button></div></section>
        </>}

        {page === 'koleksi' && <section className="page-content section-wrap"><button className="back-link" onClick={() => navigate('beranda')}><ArrowLeft size={15} /> KEMBALI KE BERANDA</button><p className="eyebrow">PICK YOUR FAVORITE</p><h1 className="page-title">Our Collection<span>.</span></h1><p className="page-lead">Temukan koleksi pilihan untuk melengkapi gaya sehari-harimu.</p><div className="filters">{['Semua', 'Abaya', 'Kaftan', 'Gamis', 'Setelan Muslimah', 'Hijab', 'Mukena'].map((item) => <button key={item} className={category === item ? 'filter active' : 'filter'} onClick={() => setCategory(item)}>{item}</button>)}<button className="sort-button">Terbaru <ChevronDown size={15} /></button></div><ProductGrid /></section>}


        {page.startsWith('produk-') && (() => { const product = catalog.find((item) => item.id === Number(page.split('-')[1])); return product ? <section className="product-detail section-wrap"><button className="back-link" onClick={() => navigate('koleksi')}><ArrowLeft size={15} /> KEMBALI KE KOLEKSI</button><div className="product-detail-layout"><img src={product.image} alt={product.name} /><div className="product-detail-copy"><p className="eyebrow">{product.tag}</p><p className="product-category">{product.category}</p><h1 className="page-title">{product.name}</h1><strong className="detail-price">{money(product.price)}</strong><p className="page-lead">Pilihan fashion ZNB Gallery untuk melengkapi gaya sehari-hari. Informasi ukuran, warna, dan ketersediaan akan dikonfirmasi sesuai katalog resmi toko.</p><button className="dark-cta" onClick={() => { addToCart(product); navigate('keranjang'); }}>TAMBAH KE KERANJANG <ShoppingBag size={16} /></button><p className="detail-note">Foto dan informasi produk pada tahap ini masih berupa contoh demo.</p></div></div></section> : <section className="section-wrap"><h1>Produk tidak ditemukan</h1><button className="dark-cta" onClick={() => navigate('koleksi')}>LIHAT KOLEKSI</button></section>; })()}

        {page === 'checkout' && <section className="checkout-page section-wrap"><button className="back-link" onClick={() => navigate('keranjang')}><ArrowLeft size={15} /> KEMBALI KE KERANJANG</button><p className="eyebrow">ALMOST YOURS</p><h1 className="page-title">Checkout<span>.</span></h1>{cart.length === 0 ? <div className="empty-cart"><h2>Keranjang masih kosong</h2><button className="dark-cta" onClick={() => navigate('koleksi')}>MULAI BELANJA</button></div> : <div className="checkout-layout"><form className="checkout-form" onSubmit={(event) => { event.preventDefault(); setNotice('Data checkout demo berhasil diperiksa. Pesanan belum dikirim dan pembayaran belum diproses.'); }}><h2>Informasi penerima</h2><label>Nama lengkap<input required value={customer.name} onChange={(event) => setCustomer({ ...customer, name: event.target.value })} placeholder="Nama penerima" /></label><label>Nomor WhatsApp<input required type="tel" value={customer.phone} onChange={(event) => setCustomer({ ...customer, phone: event.target.value })} placeholder="08xxxxxxxxxx" /></label><label>Email (opsional)<input type="email" value={customer.email} onChange={(event) => setCustomer({ ...customer, email: event.target.value })} placeholder="nama@email.com" /></label><label>Alamat lengkap<textarea required rows="4" value={customer.address} onChange={(event) => setCustomer({ ...customer, address: event.target.value })} placeholder="Jalan, nomor rumah, kecamatan, kota, kode pos" /></label><label>Catatan pesanan (opsional)<textarea rows="2" value={customer.notes} onChange={(event) => setCustomer({ ...customer, notes: event.target.value })} placeholder="Catatan tambahan" /></label><button className="dark-cta" type="submit">PERIKSA DATA PESANAN <ArrowRight size={15} /></button><p className="detail-note">Tahap demo: belum membuat pesanan ke server atau memproses pembayaran.</p></form><aside className="cart-total"><h2>Ringkasan Pesanan</h2>{cart.map((item) => <p key={item.id}><span>{item.name} × {item.quantity}</span><b>{money(item.price * item.quantity)}</b></p>)}<p className="total-line"><span>Total sementara</span><strong>{money(cartTotal)}</strong></p><small>Ongkos kirim dan metode pembayaran akan tersedia setelah integrasi layanan selesai.</small></aside></div>}</section>}

        {page === 'tentang' && <section className="about-page"><div className="about-image"><img src="https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=1400&q=85" alt="Fashion ZNB Gallery" /></div><div className="about-copy"><button className="back-link" onClick={() => navigate('beranda')}><ArrowLeft size={15} /> KEMBALI KE BERANDA</button><p className="eyebrow">THE STORY OF ZNB</p><h1 className="page-title">Style that feels<br /><em>like you.</em></h1><p>ZNB Gallery hadir untuk menemani cerita dan aktivitas sehari-hari melalui pilihan fashion yang personal, nyaman, dan mudah dipadukan.</p><p>Kami percaya setiap orang memiliki karakter dan cerita tersendiri. Karena itu, setiap pilihan gaya adalah kesempatan untuk mengekspresikan diri.</p><button className="dark-cta" onClick={() => navigate('koleksi')}>JELAJAHI KOLEKSI <ArrowRight size={16} /></button></div></section>}

        {page === 'kontak' && <section className="contact-page"><button className="back-link" onClick={() => navigate('beranda')}><ArrowLeft size={15} /> KEMBALI KE BERANDA</button><p className="eyebrow">WE WOULD LOVE TO HEAR FROM YOU</p><h1 className="page-title">Let's stay<br /><em>connected.</em></h1><p className="page-lead">Punya pertanyaan tentang produk, pemesanan, atau kolaborasi? Hubungi tim ZNB Gallery melalui kanal berikut.</p><div className="contact-card"><Instagram size={25} /><div><b>Instagram</b><span>Ikuti kabar dan koleksi terbaru ZNB Gallery</span><a href="https://instagram.com/" target="_blank" rel="noreferrer">Kunjungi Instagram <ArrowRight size={14} /></a></div></div><div className="contact-card"><ShoppingBag size={25} /><div><b>Layanan pelanggan</b><span>Informasi pemesanan dan ketersediaan produk</span><p>Kontak WhatsApp akan ditambahkan setelah nomor resmi toko dikonfirmasi.</p></div></div></section>}

        {page === 'keranjang' && <section className="cart-page section-wrap"><button className="back-link" onClick={() => navigate('koleksi')}><ArrowLeft size={15} /> LANJUT BELANJA</button><p className="eyebrow">YOUR SELECTED PIECES</p><h1 className="page-title">Shopping Bag<span>.</span></h1>{cart.length === 0 ? <div className="empty-cart"><ShoppingBag size={38} /><h2>Keranjangmu masih kosong</h2><p>Temukan produk favoritmu dan tambahkan ke keranjang.</p><button className="dark-cta" onClick={() => navigate('koleksi')}>MULAI BELANJA <ArrowRight size={16} /></button></div> : <div className="cart-layout"><div className="cart-items">{cart.map((item) => <article className="cart-item" key={item.id}><img src={item.image} alt={item.name} /><div className="cart-item-info"><small>{item.category}</small><b>{item.name}</b><strong>{money(item.price * item.quantity)}</strong><div className="quantity-control"><button aria-label="Kurangi jumlah" onClick={() => changeQuantity(item.id, -1)}><Minus size={13} /></button><span>{item.quantity}</span><button aria-label="Tambah jumlah" onClick={() => changeQuantity(item.id, 1)}><Plus size={13} /></button></div><button onClick={() => removeFromCart(item.id)}><Trash2 size={14} /> Hapus</button></div></article>)}</div><aside className="cart-total"><h2>Ringkasan Pesanan</h2><p><span>{cartCount} produk</span><b>{money(cartTotal)}</b></p><p className="total-line"><span>Total sementara</span><strong>{money(cartTotal)}</strong></p><button onClick={() => navigate('checkout')}>LANJUT CHECKOUT <ArrowRight size={15} /></button><small>Biaya pengiriman dihitung pada tahap checkout.</small></aside></div>}</section>}
      </main>

      <footer className="footer"><button className="wordmark footer-mark" onClick={() => navigate('beranda')}><span>ZNB</span><small>GALLERY</small></button><p>Wear your own story.</p><small>© {new Date().getFullYear()} ZNB Gallery. All rights reserved.</small><button className="admin-footer-link" onClick={() => navigate('admin')}>Admin toko</button></footer>
      {notice && <div className="toast" role="status">{notice}</div>}
    </div>
  );
}
