import React, { useEffect, useState } from 'react';
import { Plus, Trash2, Bot, Package, ShoppingBag, Sparkles } from 'lucide-react';

const initialForm = { name: '', category: 'Abaya', price: '', stock: '', image: '', description: '', sizes: '', colors: '' };

export default function AdminDashboard() {
  const [products, setProducts] = useState(() => {
    try { return JSON.parse(localStorage.getItem('znb-products') || '[]'); } catch { return []; }
  });
  const [form, setForm] = useState(initialForm);
  const [message, setMessage] = useState('');

  useEffect(() => { localStorage.setItem('znb-products', JSON.stringify(products)); }, [products]);

  const save = (event) => {
    event.preventDefault();
    const item = { ...form, id: Date.now(), price: Number(form.price), stock: Number(form.stock || 0), tag: 'PRODUK BARU' };
    setProducts((current) => [...current, item]);
    setForm(initialForm);
    setMessage('Produk ditambahkan pada katalog browser ini.');
  };

  return <section className="admin-page section-wrap">
    <p className="eyebrow">ZNB GALLERY MANAGEMENT</p>
    <h1 className="page-title">Admin Dashboard<span>.</span></h1>
    <p className="page-lead">Pusat pengelolaan toko dan sumber data untuk MAI Agentic Commerce.</p>
    <div className="admin-overview">
      <div><Package /><small>Produk dalam katalog lokal</small><strong>{products.length}</strong></div>
      <div><ShoppingBag /><small>Area operasional</small><strong>Pesanan & stok</strong></div>
      <div><Bot /><small>AI Agent Workspace</small><strong>Kerangka modul</strong></div>
    </div>
    <div className="admin-columns">
      <form className="admin-form" onSubmit={save}>
        <h2>Input data produk</h2>
        <label>Nama produk<input required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Contoh: Abaya Premium" /></label>
        <label>Kategori<select value={form.category} onChange={e => setForm({ ...form, category: e.target.value })}>{['Abaya','Kaftan','Gamis','Setelan Muslimah','Hijab','Mukena'].map(x => <option key={x}>{x}</option>)}</select></label>
        <div className="admin-form-row"><label>Harga (Rp)<input required type="number" min="0" value={form.price} onChange={e => setForm({ ...form, price: e.target.value })} /></label><label>Stok<input type="number" min="0" value={form.stock} onChange={e => setForm({ ...form, stock: e.target.value })} /></label></div>
        <label>URL foto produk<input value={form.image} onChange={e => setForm({ ...form, image: e.target.value })} placeholder="URL foto produk" /></label>
        <div className="admin-form-row"><label>Ukuran<input value={form.sizes} onChange={e => setForm({ ...form, sizes: e.target.value })} placeholder="S, M, L, XL" /></label><label>Warna<input value={form.colors} onChange={e => setForm({ ...form, colors: e.target.value })} placeholder="Hitam, Mocca..." /></label></div>
        <label>Deskripsi produk<textarea rows="4" value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} placeholder="Bahan, detail, ukuran, keunggulan produk" /></label>
        <button className="dark-cta" type="submit">SIMPAN PRODUK <Plus size={15} /></button>
        {message && <p className="admin-message">{message}</p>}
      </form>
      <div className="agent-panel">
        <p className="eyebrow">MAI AGENTIC COMMERCE</p><Bot size={30} />
        <h2>AI Agent Workspace</h2>
        <p>Modul ini berada di Admin Dashboard. Agen AI akan menggunakan data produk dan operasional toko yang dikelola di sini.</p>
        <div className="agent-module"><Sparkles /><span><b>Product Knowledge</b><small>Nama, foto, deskripsi, ukuran, warna, harga, dan stok</small></span></div>
        <div className="agent-module"><Bot /><span><b>Sales & Customer Agent</b><small>Menjawab pertanyaan produk dan membantu calon pembeli</small></span></div>
        <div className="agent-module"><Sparkles /><span><b>Content & Affiliate Agent</b><small>Ide konten busana muslimah dan riset kreator affiliate</small></span></div>
        <div className="agent-module"><Package /><span><b>Performance Agent</b><small>Analisis pesanan, produk populer, dan kampanye</small></span></div>
        <span className="module-status">Kerangka tampilan · backend dan koneksi AI belum diaktifkan</span>
      </div>
    </div>
    <h2 className="admin-list-title">Data produk tersimpan di browser ini</h2>
    {products.length === 0 ? <p className="page-lead">Belum ada data yang dimasukkan melalui form ini.</p> : <div className="admin-product-list">{products.map(item => <div key={item.id}><img src={item.image || 'https://images.unsplash.com/photo-1583391733958-6c78276477e3?auto=format&fit=crop&w=300&q=80'} alt={item.name} /><span><b>{item.name}</b><small>{item.category} · Rp {Number(item.price).toLocaleString('id-ID')} · Stok {item.stock}</small></span><button onClick={() => setProducts(current => current.filter(x => x.id !== item.id))}><Trash2 size={14} /> Hapus</button></div>)}</div>}
    <p className="detail-note">Penting: ini masih prototipe lokal tanpa login dan database server. Data hanya tersimpan pada browser/perangkat ini. Jangan masukkan data pelanggan atau rahasia bisnis sebelum autentikasi dan backend diaktifkan.</p>
  </section>;
}
