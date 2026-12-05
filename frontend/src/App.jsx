import React, { useMemo, useState } from 'react';
import { ArrowRight, Search, ShoppingBag, Menu, X, Heart, Instagram, ChevronDown } from 'lucide-react';

const products = [
  { id: 1, name: 'The Everyday Shirt', category: 'Atasan', price: 189000, tag: 'BEST SELLER', image: 'https://images.unsplash.com/photo-1598554747436-c9293d6a588f?auto=format&fit=crop&w=900&q=85' },
  { id: 2, name: 'Soft Form Outer', category: 'Outerwear', price: 279000, tag: 'NEW ARRIVAL', image: 'https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=900&q=85' },
  { id: 3, name: 'Essential Daily Bag', category: 'Aksesori', price: 219000, tag: 'POPULAR', image: 'https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=900&q=85' },
  { id: 4, name: 'Modern Classic Set', category: 'Setelan', price: 329000, tag: 'LIMITED', image: 'https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=900&q=85' },
];

const money = (value) => new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(value);

export default function App() {
  const [cart, setCart] = useState([]);
  const [category, setCategory] = useState('Semua');
  const [query, setQuery] = useState('');
  const [menuOpen, setMenuOpen] = useState(false);
  const [notice, setNotice] = useState('');

  const visibleProducts = useMemo(() => products.filter((product) =>
    (category === 'Semua' || product.category === category) &&
    product.name.toLowerCase().includes(query.toLowerCase())
  ), [category, query]);

  const addToCart = (product) => {
    setCart((current) => [...current, product]);
    setNotice(product.name + ' ditambahkan ke keranjang');
    window.setTimeout(() => setNotice(''), 2400);
  };

  const cartTotal = cart.reduce((total, item) => total + item.price, 0);

  return (
    <div className="site-shell">
      <div className="announcement">WELCOME TO ZNB GALLERY · DISCOVER YOUR EVERYDAY STYLE</div>
      <header className="header">
        <button className="icon-button mobile-menu" aria-label="Buka menu" onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? <X /> : <Menu />}</button>
        <a className="wordmark" href="#"><span>ZNB</span><small>GALLERY</small></a>
        <nav className={menuOpen ? 'nav nav-open' : 'nav'}>
          <a href="#koleksi" onClick={() => setMenuOpen(false)}>Koleksi</a>
          <a href="#tentang" onClick={() => setMenuOpen(false)}>Tentang Kami</a>
          <a href="#kontak" onClick={() => setMenuOpen(false)}>Kontak</a>
        </nav>
        <div className="header-actions">
          <label className="search-box"><Search size={17} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Cari produk..." /></label>
          <button className="cart-button" aria-label="Keranjang belanja"><ShoppingBag size={19} /><span>Keranjang</span><b>{cart.length}</b></button>
        </div>
      </header>

      <main>
        <section className="hero">
          <img className="hero-image" src="https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=2000&q=90" alt="Koleksi fashion ZNB Gallery" />
          <div className="hero-shade" />
          <div className="hero-copy">
            <p className="eyebrow light">CURATED FOR YOUR EVERYDAY</p>
            <h1>Wear your<br /><em>own story.</em></h1>
            <p className="hero-description">Pilihan gaya yang terasa personal. Temukan koleksi favoritmu bersama ZNB Gallery.</p>
            <a className="light-cta" href="#koleksi">JELAJAHI KOLEKSI <ArrowRight size={17} /></a>
          </div>
          <div className="hero-index">01 <span /> 04</div>
        </section>

        <section className="intro" id="tentang">
          <p className="eyebrow">THE ZNB EDIT</p>
          <h2>Style that feels<br /><em>like you.</em></h2>
          <p>Kami percaya gaya terbaik adalah gaya yang membuatmu nyaman menjadi diri sendiri. Temukan pilihan fashion untuk menemani setiap cerita.</p>
        </section>

        <section className="collection section-wrap" id="koleksi">
          <div className="section-heading">
            <div><p className="eyebrow">PICK YOUR FAVORITE</p><h2>Our Collection<span>.</span></h2></div>
            <a href="#koleksi" className="text-link">LIHAT SEMUA <ArrowRight size={16} /></a>
          </div>
          <div className="filters">
            {['Semua', 'Atasan', 'Outerwear', 'Aksesori', 'Setelan'].map((item) => <button key={item} className={category === item ? 'filter active' : 'filter'} onClick={() => setCategory(item)}>{item}</button>)}
            <button className="sort-button">Terbaru <ChevronDown size={15} /></button>
          </div>
          <div className="product-grid">
            {visibleProducts.map((product) => (
              <article className="product-card" key={product.id}>
                <div className="product-image-wrap"><img src={product.image} alt={product.name} /><span className="product-tag">{product.tag}</span><button className="favorite" aria-label="Simpan produk"><Heart size={17} /></button><button className="quick-add" onClick={() => addToCart(product)}>+ TAMBAH KE KERANJANG</button></div>
                <div className="product-info"><div><p className="product-category">{product.category}</p><h3>{product.name}</h3></div><strong>{money(product.price)}</strong></div>
              </article>
            ))}
          </div>
          {visibleProducts.length === 0 && <p className="empty-state">Produk tidak ditemukan. Coba kata kunci lain.</p>}
        </section>

        <section className="editorial">
          <div className="editorial-image"><img src="https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=1200&q=85" alt="Inspirasi gaya ZNB Gallery" /></div>
          <div className="editorial-copy"><p className="eyebrow light">A LITTLE NOTE FROM US</p><h2>Everyday pieces.<br /><em>Endless stories.</em></h2><p>Kurasi pilihan untuk menemani langkahmu, dari hari yang sederhana hingga momen yang istimewa.</p><a href="#koleksi" className="light-cta">TEMUKAN GAYAMU <ArrowRight size={17} /></a></div>
        </section>

        <section className="newsletter" id="kontak"><p className="eyebrow">STAY IN THE LOOP</p><h2>Good things, delivered.</h2><p>Ikuti perjalanan dan kabar koleksi terbaru ZNB Gallery.</p><a className="newsletter-link" href="https://instagram.com/" target="_blank" rel="noreferrer"><Instagram size={18} /> FOLLOW OUR INSTAGRAM <ArrowRight size={16} /></a></section>
      </main>

      <footer className="footer"><a className="wordmark footer-mark" href="#"><span>ZNB</span><small>GALLERY</small></a><p>Wear your own story.</p><small>© {new Date().getFullYear()} ZNB Gallery. All rights reserved.</small></footer>
      {notice && <div className="toast" role="status">{notice}</div>}
      {cart.length > 0 && <div className="cart-summary"><div><b>{cart.length} item di keranjang</b><small>Total sementara: {money(cartTotal)}</small></div><button onClick={() => setNotice('Fitur checkout akan diaktifkan pada tahap integrasi transaksi.')}>LANJUT CHECKOUT <ArrowRight size={15} /></button></div>}
    </div>
  );
}