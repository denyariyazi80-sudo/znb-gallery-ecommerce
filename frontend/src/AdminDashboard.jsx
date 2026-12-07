import React, { useEffect, useState } from 'react';
import { Plus, Trash2, Bot, Package, ShoppingBag, Sparkles, RefreshCw, LogOut } from 'lucide-react';
import RewardAdmin from './RewardAdmin.jsx';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
const orderStatusOptions = { pending: ['pending', 'processing', 'cancelled'], processing: ['processing', 'shipped', 'cancelled'], shipped: ['shipped', 'completed'], completed: ['completed'], cancelled: ['cancelled'] };
const initialForm = { name: '', category: 'Abaya', price: '', stock: '', image_url: '', description: '', sizes: '', colors: '', variantLines: '', tag: 'PRODUK BARU' };
const toProduct = (item) => ({ ...item, image: item.image_url || item.image || '' });
const toPayload = (form) => {
  const variants = (form.variantLines || '').split('\n').map(line => line.trim()).filter(Boolean).map((line, index) => {
    const [sku, size, color, stock, price] = line.split('|').map(value => value.trim());
    if (!size || !color || !/^\d+$/.test(stock || '')) throw new Error('Baris varian ' + (index + 1) + ' harus berformat SKU|Ukuran|Warna|Stok|HargaOpsional.');
    if (price && !/^\d+$/.test(price)) throw new Error('Harga varian pada baris ' + (index + 1) + ' harus berupa angka.');
    return { sku: sku || null, size, color, stock: Number(stock), price_override: price ? Number(price) : null, is_active: true };
  });
  return { ...form, variantLines: undefined, variants: variants.length ? variants : null, price: Number(form.price), stock: Number(form.stock || 0), image_url: form.image_url || null };
};

export default function AdminDashboard() {
  const [products, setProducts] = useState([]);
  const [orders, setOrders] = useState([]);
  const [inventory, setInventory] = useState(null);
  const [salesReport, setSalesReport] = useState(null);
  const [inventoryMovements, setInventoryMovements] = useState([]);
  const [adjustment, setAdjustment] = useState({ product_id: '', variant_id: '', quantity_delta: '', reason: '' });
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [form, setForm] = useState(initialForm);
  const [editingId, setEditingId] = useState(null);
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [token, setToken] = useState(() => localStorage.getItem('znb-admin-token') || '');
  const [loginForm, setLoginForm] = useState({ username: '', password: '' });
  const [authChecking, setAuthChecking] = useState(true);

  const loadProducts = async () => {
    setLoading(true);
    try {
      const response = await fetch(API_BASE + '/api/products');
      if (!response.ok) throw new Error('API mengembalikan HTTP ' + response.status);
      const data = await response.json();
      setProducts(data.map(toProduct));
      setMessage('Terhubung ke database ZNB Gallery.');
    } catch (error) {
      setMessage('Belum dapat terhubung ke API. Periksa backend dan VITE_API_BASE_URL. ' + error.message);
    } finally {
      setLoading(false);
    }
  };

  const loadInventory = async (authToken = token) => {
    try {
      const response = await fetch(API_BASE + '/api/admin/inventory?low_stock_threshold=5', {
        headers: { Authorization: 'Bearer ' + authToken },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Gagal memuat inventori.');
      setInventory(data);
    } catch (error) { setMessage(error.message); }
  };

  const loadSalesReport = async (authToken = token) => {
    try {
      const response = await fetch(API_BASE + '/api/admin/reports/sales', {
        headers: { Authorization: 'Bearer ' + authToken },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Gagal memuat laporan penjualan.');
      setSalesReport(data);
    } catch (error) { setMessage(error.message); }
  };

  const loadInventoryMovements = async (authToken = token) => {
    try {
      const response = await fetch(API_BASE + '/api/admin/inventory/movements?limit=30', {
        headers: { Authorization: 'Bearer ' + authToken },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Gagal memuat riwayat stok.');
      setInventoryMovements(data.items || []);
    } catch (error) { setMessage(error.message); }
  };

  const submitInventoryAdjustment = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const response = await fetch(API_BASE + '/api/admin/inventory/adjustments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
        body: JSON.stringify({
          product_id: Number(adjustment.product_id),
          variant_id: adjustment.variant_id ? Number(adjustment.variant_id) : null,
          quantity_delta: Number(adjustment.quantity_delta),
          reason: adjustment.reason.trim(),
          idempotency_key: crypto.randomUUID(),
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Penyesuaian stok gagal.');
      setAdjustment({ product_id: '', variant_id: '', quantity_delta: '', reason: '' });
      setMessage('Penyesuaian stok berhasil dicatat dalam audit inventori.');
      await Promise.all([loadProducts(), loadInventory(), loadInventoryMovements()]);
    } catch (error) {
      setMessage(error.message);
    } finally { setSaving(false); }
  };

  const loadOrders = async (authToken = token) => {
    setOrdersLoading(true);
    try {
      const response = await fetch(API_BASE + '/api/admin/orders', {
        headers: { Authorization: 'Bearer ' + authToken },
      });
      if (!response.ok) throw new Error('Gagal memuat pesanan (HTTP ' + response.status + ').');
      setOrders(await response.json());
    } catch (error) {
      setMessage(error.message);
    } finally {
      setOrdersLoading(false);
    }
  };

  const changeOrderStatus = async (orderNumber, nextStatus) => {
    try {
      const response = await fetch(API_BASE + '/api/admin/orders/' + encodeURIComponent(orderNumber) + '/status?order_status=' + encodeURIComponent(nextStatus), {
        method: 'PATCH',
        headers: { Authorization: 'Bearer ' + token },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Status pesanan gagal diperbarui.');
      setOrders((current) => current.map((order) => order.order_number === orderNumber ? data : order));
      setMessage('Status pesanan ' + orderNumber + ' diperbarui.');
      await Promise.all([loadInventory(), loadInventoryMovements(), loadSalesReport()]);
    } catch (error) {
      setMessage(error.message);
    }
  };

  const changePaymentStatus = async (orderNumber, nextStatus) => {
    try {
      const response = await fetch(API_BASE + '/api/admin/orders/' + encodeURIComponent(orderNumber) + '/payment-status?payment_status=' + encodeURIComponent(nextStatus), {
        method: 'PATCH',
        headers: { Authorization: 'Bearer ' + token },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Status pembayaran gagal diperbarui.');
      setOrders((current) => current.map((order) => order.order_number === orderNumber ? data : order));
      setMessage('Status pembayaran ' + orderNumber + ' diperbarui.');
      await loadSalesReport();
    } catch (error) {
      setMessage(error.message);
    }
  };

  const bookShipping = async (orderNumber) => {
    try {
      const response = await fetch(API_BASE + '/api/admin/orders/' + encodeURIComponent(orderNumber) + '/shipping/book', {
        method: 'POST',
        headers: { Authorization: 'Bearer ' + token },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Booking pengiriman gagal.');
      setMessage('Pengiriman dibuat di Biteship. Resi: ' + (data.tracking_number || 'menunggu resi'));
      await loadOrders();
    } catch (error) {
      setMessage(error.message);
    }
  };

  const updateShipping = async (orderNumber) => {
    const shipping_courier = window.prompt('Nama kurir/ekspedisi (contoh: JNE, J&T, SiCepat):');
    if (!shipping_courier || !shipping_courier.trim()) return;
    const tracking_number = window.prompt('Masukkan nomor resi:');
    if (!tracking_number || !tracking_number.trim()) return;
    const shippingCostInput = window.prompt('Masukkan ongkos kirim dalam rupiah (angka saja):', '0');
    if (shippingCostInput === null || !/^\d+$/.test(shippingCostInput.trim())) { setMessage('Ongkos kirim harus berupa angka rupiah.'); return; }
    try {
      const response = await fetch(API_BASE + '/api/admin/orders/' + encodeURIComponent(orderNumber) + '/shipping', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
        body: JSON.stringify({ shipping_courier: shipping_courier.trim(), tracking_number: tracking_number.trim(), shipping_cost: Number(shippingCostInput) }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Data pengiriman gagal disimpan.');
      setOrders((current) => current.map((order) => order.order_number === orderNumber ? data : order));
      setMessage('Data pengiriman ' + orderNumber + ' berhasil diperbarui.');
      await loadSalesReport();
    } catch (error) {
      setMessage(error.message);
    }
  };

  useEffect(() => {
    const verifySession = async () => {
      if (!token) { setAuthChecking(false); return; }
      try {
        const response = await fetch(API_BASE + '/api/auth/me', {
          headers: { Authorization: 'Bearer ' + token },
        });
        if (!response.ok) throw new Error('Sesi admin tidak berlaku.');
        await loadProducts();
        await loadOrders();
        await loadInventory();
        await loadInventoryMovements();
        await loadSalesReport();
      } catch {
        localStorage.removeItem('znb-admin-token');
        setToken('');
        setMessage('Sesi admin berakhir. Silakan login kembali.');
      } finally {
        setAuthChecking(false);
      }
    };
    verifySession();
  }, []);

  const login = async (event) => {
    event.preventDefault();
    setSaving(true);
    setMessage('');
    try {
      const response = await fetch(API_BASE + '/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(loginForm),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Login gagal.');
      localStorage.setItem('znb-admin-token', data.access_token);
      setToken(data.access_token);
      setLoginForm({ username: '', password: '' });
      setMessage('Login admin berhasil.');
      await loadProducts();
      await loadOrders(data.access_token);
      await loadInventory(data.access_token);
      await loadInventoryMovements(data.access_token);
      await loadSalesReport(data.access_token);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setSaving(false);
      setAuthChecking(false);
    }
  };

  const logout = () => {
    localStorage.removeItem('znb-admin-token');
    setToken('');
    setMessage('Kamu sudah logout.');
  };

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    setMessage('');
    try {
      const productPayload = toPayload(form);
      const response = await fetch(API_BASE + (editingId ? '/api/products/' + editingId : '/api/products'), {
        method: editingId ? 'PUT' : 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
        body: JSON.stringify(productPayload),
      });
      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));
        throw new Error(detail.detail ? JSON.stringify(detail.detail) : 'HTTP ' + response.status);
      }
      const savedProduct = toProduct(await response.json());
      setProducts((current) => editingId
        ? current.map((item) => item.id === savedProduct.id ? savedProduct : item)
        : [savedProduct, ...current]);
      setForm(initialForm);
      setEditingId(null);
      setMessage(editingId ? 'Produk berhasil diperbarui.' : 'Produk berhasil disimpan ke database server.');
      await Promise.all([loadInventory(), loadInventoryMovements()]);
    } catch (error) {
      setMessage('Gagal menyimpan produk: ' + error.message);
    } finally {
      setSaving(false);
    }
  };

  const editProduct = (item) => {
    setEditingId(item.id);
    setForm({
      name: item.name || '',
      category: item.category || 'Abaya',
      price: String(item.price ?? ''),
      stock: String(item.stock ?? ''),
      image_url: item.image_url || item.image || '',
      description: item.description || '',
      sizes: item.sizes || '',
      colors: item.colors || '',
      variantLines: (item.variants || []).map(v => [v.sku, v.size, v.color, v.stock, v.price_override ?? ''].join('|')).join('\n'),
      tag: item.tag || 'PRODUK BARU',
    });
    window.scrollTo({ top: 0, behavior: 'smooth' });
    setMessage('Mode edit produk ' + item.name + '.');
  };

  const cancelEdit = () => {
    setEditingId(null);
    setForm(initialForm);
    setMessage('Perubahan produk dibatalkan.');
  };

  const remove = async (id) => {
    if (!window.confirm('Hapus produk ini dari database?')) return;
    try {
      const response = await fetch(API_BASE + '/api/products/' + id, { method: 'DELETE', headers: { Authorization: 'Bearer ' + token } });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      setProducts((current) => current.filter((item) => item.id !== id));
      setMessage('Produk berhasil dihapus dari database.');
    } catch (error) {
      setMessage('Gagal menghapus produk: ' + error.message);
    }
  };

  if (authChecking) return <section className="admin-page section-wrap"><p className="page-lead">Memeriksa sesi administrator...</p></section>;

  if (!token) return <section className="admin-page section-wrap">
    <p className="eyebrow">ZNB GALLERY MANAGEMENT</p>
    <h1 className="page-title">Admin Login<span>.</span></h1>
    <p className="page-lead">Masuk untuk mengelola katalog dan operasional toko.</p>
    <form className="admin-form" onSubmit={login}>
      <label>Username admin<input required autoComplete="username" value={loginForm.username} onChange={e => setLoginForm({ ...loginForm, username: e.target.value })} /></label>
      <label>Password<input required type="password" autoComplete="current-password" value={loginForm.password} onChange={e => setLoginForm({ ...loginForm, password: e.target.value })} /></label>
      <button className="dark-cta" type="submit" disabled={saving}>{saving ? 'MEMERIKSA...' : 'LOGIN ADMIN'}</button>
      {message && <p className="admin-message" role="status">{message}</p>}
    </form>
  </section>;

  return <section className="admin-page section-wrap">
    <p className="eyebrow">ZNB GALLERY MANAGEMENT</p>
    <h1 className="page-title">Admin Dashboard<span>.</span></h1>
    <p className="page-lead">Pusat pengelolaan toko dan sumber data untuk MAI Agentic Commerce.</p><button className="back-link" onClick={logout}><LogOut size={14}/> LOGOUT ADMIN</button>
    <div className="admin-overview">
      <div><Package /><small>Produk di database</small><strong>{products.length}</strong></div>
      <div><ShoppingBag /><small>Area operasional</small><strong>Pesanan & stok</strong></div>
      <div><Bot /><small>AI Agent Workspace</small><strong>Kerangka modul</strong></div>
    </div>
<section className="agent-panel" style={{ margin: '24px 0' }}>
      <div className="admin-list-heading"><div><p className="eyebrow">INVENTORY CONTROL</p><h2 className="admin-list-title">Ringkasan Inventori</h2></div><button type="button" onClick={() => loadInventory()}><RefreshCw size={14}/> Refresh stok</button></div>
      {inventory ? <><div className="admin-overview"><div><Package/><small>Total produk</small><strong>{inventory.total_products}</strong></div><div><ShoppingBag/><small>Total unit stok</small><strong>{inventory.total_stock_units}</strong></div><div><Bot/><small>Produk perlu perhatian</small><strong>{inventory.low_stock_products.length}</strong></div></div>
      {inventory.low_stock_products.length ? <div className="admin-product-list">{inventory.low_stock_products.map(item => <article className="admin-order-card" key={item.product_id}><b>{item.name}</b><small>Total stok: {item.stock}</small>{item.low_stock_variants.map(variant => <small key={variant.sku}>SKU {variant.sku} · {variant.size}/{variant.color} · Stok {variant.stock}</small>)}</article>)}</div> : <p className="detail-note">Tidak ada stok yang berada di bawah batas minimum 5 unit.</p>}</> : <p className="detail-note">Memuat data inventori...</p>}
    </section>
    <section className="agent-panel" style={{ margin: '24px 0' }}>
      <div className="admin-list-heading"><div><p className="eyebrow">SALES PERFORMANCE</p><h2 className="admin-list-title">Laporan Penjualan</h2></div><button type="button" onClick={() => loadSalesReport()}><RefreshCw size={14}/> Refresh laporan</button></div>
      {salesReport ? <>
        <div className="admin-overview">
          <div><ShoppingBag/><small>Total pesanan</small><strong>{salesReport.order_count}</strong></div>
          <div><Package/><small>Pesanan lunas</small><strong>{salesReport.paid_order_count}</strong></div>
          <div><Sparkles/><small>Pendapatan diterima</small><strong>{new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(salesReport.gross_paid)}</strong></div>
        </div>
        <div className="admin-overview">
          <div><small>Penjualan produk</small><strong>{new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(salesReport.product_revenue)}</strong></div>
          <div><small>Ongkir dari pesanan lunas</small><strong>{new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(salesReport.shipping_revenue)}</strong></div>
          <div><small>Rata-rata pesanan lunas</small><strong>{new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(salesReport.average_order_value)}</strong></div>
        </div>
        {salesReport.top_products.length > 0 && <div className="admin-product-list">{salesReport.top_products.slice(0, 5).map(item => <article className="admin-order-card" key={item.product_name}><b>{item.product_name}</b><small>Terjual {item.quantity} unit · {new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(item.revenue)}</small></article>)}</div>}
      </> : <p className="detail-note">Memuat laporan penjualan...</p>}
    </section>
    <section className="agent-panel" style={{ margin: '24px 0' }}>
      <div className="admin-list-heading"><div><p className="eyebrow">STOCK AUDIT</p><h2 className="admin-list-title">Penyesuaian & Riwayat Stok</h2></div><button type="button" onClick={() => loadInventoryMovements()}><RefreshCw size={14}/> Refresh riwayat</button></div>
      <form className="admin-form" onSubmit={submitInventoryAdjustment}>
        <label>Produk<select required value={adjustment.product_id} onChange={e => setAdjustment({ ...adjustment, product_id: e.target.value, variant_id: '' })}><option value="">Pilih produk</option>{products.map(product => <option key={product.id} value={product.id}>{product.name}</option>)}</select></label>
        {adjustment.product_id && products.find(product => product.id === Number(adjustment.product_id))?.variants?.length > 0 && <label>SKU / Varian<select value={adjustment.variant_id} onChange={e => setAdjustment({ ...adjustment, variant_id: e.target.value })}><option value="" disabled>Pilih SKU</option>{products.find(product => product.id === Number(adjustment.product_id)).variants.map(variant => <option key={variant.id} value={variant.id}>{variant.sku} · {variant.size}/{variant.color} · stok {variant.stock}</option>)}</select></label>}
        <div className="admin-form-row"><label>Perubahan stok (+ masuk, - koreksi)<input required type="number" value={adjustment.quantity_delta} onChange={e => setAdjustment({ ...adjustment, quantity_delta: e.target.value })} placeholder="Contoh: 10 atau -2" /></label><label>Alasan<input required minLength="3" maxLength="500" value={adjustment.reason} onChange={e => setAdjustment({ ...adjustment, reason: e.target.value })} placeholder="Contoh: Restock pemasok" /></label></div>
        <button className="dark-cta" type="submit" disabled={saving || !adjustment.product_id || !adjustment.quantity_delta || !adjustment.reason.trim()}>{saving ? 'MENYIMPAN...' : 'CATAT PERUBAHAN STOK'} <Package size={15}/></button>
      </form>
      <div className="admin-product-list">{inventoryMovements.map(row => {
        const movementProduct = products.find(product => product.id === row.product_id);
        const movementVariant = movementProduct?.variants?.find(variant => variant.id === row.variant_id);
        return <article className="admin-order-card" key={row.id}><b>{row.movement_type.replaceAll('_', ' ').toUpperCase()} · {row.quantity_delta > 0 ? '+' : ''}{row.quantity_delta} unit</b><small>{movementProduct?.name || 'Produk #' + row.product_id}{movementVariant ? ' · ' + movementVariant.sku + ' · ' + movementVariant.size + '/' + movementVariant.color : ''} · stok {row.stock_before} → {row.stock_after}</small><small>{row.notes} · {row.reference_id || 'Tanpa referensi'}</small><small>{new Date(row.created_at).toLocaleString('id-ID')}</small></article>;
      })}</div>
      {!inventoryMovements.length && <p className="detail-note">Belum ada riwayat pergerakan stok.</p>}
    </section>
    <div className="admin-columns">
      <form className="admin-form" onSubmit={save}>
        <h2>{editingId ? 'Edit data produk' : 'Input data produk'}</h2>
        <label>Nama produk<input required minLength="2" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Contoh: Abaya Premium" /></label>
        <label>Kategori<select value={form.category} onChange={e => setForm({ ...form, category: e.target.value })}>{['Abaya','Kaftan','Gamis','Setelan Muslimah','Hijab','Mukena'].map(x => <option key={x}>{x}</option>)}</select></label>
        <div className="admin-form-row"><label>Harga (Rp)<input required type="number" min="0" value={form.price} onChange={e => setForm({ ...form, price: e.target.value })} /></label><label>Stok<input type="number" min="0" value={form.stock} onChange={e => setForm({ ...form, stock: e.target.value })} /></label></div>
        <label>URL foto produk<input value={form.image_url} onChange={e => setForm({ ...form, image_url: e.target.value })} placeholder="URL foto produk" /></label>
        <div className="admin-form-row"><label>Ukuran<input value={form.sizes} onChange={e => setForm({ ...form, sizes: e.target.value })} placeholder="S, M, L, XL" /></label><label>Warna<input value={form.colors} onChange={e => setForm({ ...form, colors: e.target.value })} placeholder="Hitam, Mocca..." /></label></div>
        <label>Varian stok per SKU<textarea rows="5" value={form.variantLines} onChange={e => setForm({ ...form, variantLines: e.target.value })} placeholder={'ZNB-ABY-S-HITAM|S|Hitam|5|\nZNB-ABY-M-HITAM|M|Hitam|8|\nZNB-ABY-L-MOCCA|L|Mocca|4|295000'} /><small>Satu varian per baris: SKU|Ukuran|Warna|Stok|Harga khusus (opsional). Kosongkan jika memakai stok umum.</small></label>
        <label>Deskripsi produk<textarea rows="4" value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} placeholder="Bahan, detail, ukuran, keunggulan produk" /></label>
        <button className="dark-cta" type="submit" disabled={saving}>{saving ? 'MENYIMPAN...' : editingId ? 'SIMPAN PERUBAHAN' : 'SIMPAN KE DATABASE'} <Plus size={15} /></button>
        {editingId && <button type="button" className="back-link" onClick={cancelEdit}>BATAL EDIT</button>}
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
        <span className="module-status">Kerangka modul · koneksi AI akan dibuat setelah data operasional siap</span>
      </div>
    </div>
    <div className="admin-list-heading"><h2 className="admin-list-title">Katalog dari database server</h2><button onClick={loadProducts}><RefreshCw size={14}/> Refresh</button></div>
    {loading ? <p className="page-lead">Memuat produk...</p> : products.length === 0 ? <p className="page-lead">Belum ada produk di database.</p> : <div className="admin-product-list">{products.map(item => <div key={item.id}><img src={item.image || 'https://amirahboutique.com/cdn/shop/files/210BF45C-7E9D-4068-83FE-3497B5A36359.jpg?v=1739832734'} alt={item.name} /><span><b>{item.name}</b><small>{item.category} · Rp {Number(item.price).toLocaleString('id-ID')} · Stok {item.stock}</small>{item.variants?.filter(v => v.is_active).length > 0 && <small>{item.variants.filter(v => v.is_active).map(v => v.sku + ' · ' + v.size + '/' + v.color + ' · ' + v.stock + ' unit').join(' | ')}</small>}</span><button onClick={() => editProduct(item)}>Edit</button><button onClick={() => remove(item.id)}><Trash2 size={14} /> Hapus</button></div>)}</div>}
    <div className="admin-list-heading"><h2 className="admin-list-title">Pesanan pelanggan</h2><button onClick={loadOrders}><RefreshCw size={14}/> Refresh pesanan</button></div>
    {ordersLoading ? <p className="page-lead">Memuat pesanan...</p> : orders.length === 0 ? <p className="page-lead">Belum ada pesanan masuk.</p> : <div className="admin-product-list">{orders.map((order) => <article key={order.order_number} className="admin-order-card">
      <div><b>{order.order_number}</b><small>{new Date(order.created_at).toLocaleString('id-ID')} · {order.customer_name} · {order.customer_phone}</small><small>{order.shipping_address}</small><small>{order.items.map((item) => item.product_name + (item.size ? ' · ' + item.size : '') + (item.color ? ' · ' + item.color : '') + ' × ' + item.quantity).join(', ')}</small><strong>Rp {Number(order.total).toLocaleString('id-ID')} · {order.payment_method === 'cod' ? 'COD' : order.payment_method === 'midtrans_snap' ? 'Midtrans online' : order.payment_method === 'qris_manual' ? 'QRIS manual' : 'Transfer manual'}</strong><small>Status pembayaran: {order.payment_status}</small></div>
      <label>Status pesanan<select value={order.order_status} onChange={(event) => changeOrderStatus(order.order_number, event.target.value)}>{(orderStatusOptions[order.order_status] || [order.order_status]).map((status) => <option key={status} value={status}>{status}</option>)}</select></label><label>Status pembayaran<select value={order.payment_status} onChange={(event) => changePaymentStatus(order.order_number, event.target.value)}>{['pending','paid','failed','refunded'].map((status) => <option key={status} value={status}>{status}</option>)}</select></label><small>Ekspedisi: {order.shipping_courier || 'Belum diatur'} · {order.shipping_service || ''} · Resi: {order.tracking_number || '-'}</small><small>Status pengiriman: {order.shipping_status || 'Belum dibuat'}</small>{order.actual_shipping_cost != null && <small>Ongkir aktual Biteship: Rp {Number(order.actual_shipping_cost).toLocaleString('id-ID')}</small>}<strong>Total termasuk ongkir: Rp {Number(order.total).toLocaleString('id-ID')}</strong>{order.shipping_quote_id && !order.biteship_order_id && order.order_status === 'processing' ? <button type="button" onClick={() => bookShipping(order.order_number)}>Buat pengiriman via Biteship</button> : order.shipping_quote_id && !order.biteship_order_id ? <small>Ubah status ke processing sebelum booking kurir.</small> : <button type="button" onClick={() => updateShipping(order.order_number)}>Atur kurir & nomor resi manual</button>}
    </article>)}</div>}
        <RewardAdmin token={token} />
        <p className="detail-note">Akses pengelolaan dilindungi login admin. Jangan menyimpan kredensial di source code.</p>
  </section>;
}
