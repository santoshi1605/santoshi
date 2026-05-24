// =============================================
// DADA KUNDA CHAHA - Main JavaScript
// =============================================

// ── Update cart badge from Flask session
function updateCartBadges() {
  fetch('/cart_count')
    .then(function(r) { return r.json(); })
    .then(function(data) {
      const count = data.count || 0;
      document.querySelectorAll('.cart-count').forEach(function(el) {
        el.textContent = count;
      });
      document.querySelectorAll('.float-cart-count').forEach(function(el) {
        el.textContent = count;
      });
      const fb = document.getElementById('floatCart');
      if (fb) fb.style.display = count > 0 ? 'flex' : 'none';
    })
    .catch(function() {});
}

// ── Add to Cart — sends to Flask
function addToCart(btn, name, price) {
  const orig = btn.innerHTML;
  btn.classList.add('added');
  btn.innerHTML = '✓ Added!';
  btn.disabled = true;

  fetch('/add_to_cart_ajax', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: name, price: price })
  })
  .then(function(r) { return r.json(); })
  .then(function(data) {
    if (data.status === 'login') {
      window.location.href = '/login';
    } else {
      updateCartBadges();
    }
  })
  .catch(function() {})
  .finally(function() {
    setTimeout(function() {
      btn.classList.remove('added');
      btn.innerHTML = orig;
      btn.disabled = false;
    }, 1300);
  });
}

// ── Search filter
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
  if (noRes) noRes.style.display = (shown === 0 && q) ? 'block' : 'none';
  const info = document.getElementById('search-info');
  if (info) info.textContent = q ? shown + ' result(s) for "' + query + '"' : '';
}

// ── Category chips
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

// ── Init
document.addEventListener('DOMContentLoaded', function() {
  updateCartBadges();

  // Live search as user types
  const searchInput = document.getElementById('heroSearch');
  if (searchInput) {
    searchInput.addEventListener('input', function() {
      const menuSec = document.getElementById('menuSection');
      if (menuSec && this.value.length === 1) {
        menuSec.scrollIntoView({ behavior: 'smooth' });
      }
      filterItems(this.value);
    });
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
