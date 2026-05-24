// =============================================
// DADA KUNDA CHAHA - Main JavaScript
// =============================================

// ── Cart stored in localStorage (syncs with Flask session on add)
let cart = JSON.parse(localStorage.getItem('dkc_cart') || '[]');

function saveCart()  { localStorage.setItem('dkc_cart', JSON.stringify(cart)); }

function getCartCount() { return cart.reduce((s, i) => s + i.qty, 0); }

function updateCartBadges() {
  const count = getCartCount();
  document.querySelectorAll('.cart-count').forEach(el => el.textContent = count);
  document.querySelectorAll('.float-cart-count').forEach(el => el.textContent = count);
  const fb = document.getElementById('floatCart');
  if (fb) fb.style.display = count > 0 ? 'flex' : 'none';
}

// ── Add to Cart
function addToCart(btn, name, price) {
  const existing = cart.find(i => i.name === name);
  if (existing) { existing.qty += 1; }
  else { cart.push({ name: name, price: price, qty: 1 }); }
  saveCart();
  updateCartBadges();

  // Button feedback
  const orig = btn.innerHTML;
  btn.classList.add('added');
  btn.innerHTML = '✓ Added!';
  setTimeout(function() {
    btn.classList.remove('added');
    btn.innerHTML = orig;
  }, 1300);
}

// ── Search / filter tea items (used on index & order pages)
function filterItems(query) {
  const q = query.toLowerCase().trim();
  const items = document.querySelectorAll('.tea-item');
  let shown = 0;
  items.forEach(function(item) {
    const name = (item.dataset.name || '').toLowerCase();
    const cat  = (item.dataset.cat  || '').toLowerCase();
    if (!q || name.includes(q) || cat.includes(q)) {
      item.style.display = '';
      shown++;
    } else {
      item.style.display = 'none';
    }
  });
  const noRes = document.getElementById('no-results');
  if (noRes) noRes.style.display = shown === 0 ? 'block' : 'none';
  const info = document.getElementById('search-info');
  if (info) info.textContent = q ? shown + ' result(s) for "' + query + '"' : '';
}

// ── Category filter chips
function filterByCategory(cat) {
  document.querySelectorAll('.cat-chip').forEach(function(c) {
    c.classList.toggle('active', c.dataset.cat === cat);
  });
  const items = document.querySelectorAll('.tea-item');
  let shown = 0;
  items.forEach(function(item) {
    if (cat === 'all' || (item.dataset.cat || '').includes(cat)) {
      item.style.display = '';
      shown++;
    } else {
      item.style.display = 'none';
    }
  });
  const noRes = document.getElementById('no-results');
  if (noRes) noRes.style.display = shown === 0 ? 'block' : 'none';
}

// ── Init on every page load
document.addEventListener('DOMContentLoaded', function() {
  updateCartBadges();

  // Search input on hero
  const searchInput = document.getElementById('heroSearch');
  if (searchInput) {
    searchInput.addEventListener('keydown', function(e) {
      if (e.key === 'Enter') {
        const menuSec = document.getElementById('menuSection');
        if (menuSec) menuSec.scrollIntoView({ behavior: 'smooth' });
        filterItems(this.value);
      }
    });
  }

  // Category chips
  document.querySelectorAll('.cat-chip').forEach(function(chip) {
    chip.addEventListener('click', function(e) {
      e.preventDefault();
      filterByCategory(this.dataset.cat);
    });
  });
});
