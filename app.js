(function () {
  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function telHref(phone) {
    return 'tel:' + String(phone).replace(/[^0-9+]/g, '');
  }

  var DAY_ORDER = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

  function openDaysText(hours) {
    if (!hours || !hours.length) return 'Not listed';
    var openDays = {};
    for (var i = 0; i < hours.length; i++) {
      var days = String(hours[i][0]);
      var time = String(hours[i][1] || '');
      if (time.trim().toLowerCase() === 'closed') continue;
      var label = days.trim();
      if (/^(daily|mon[–-]sun|all days|every day)$/i.test(label)) return 'daily';
      var parts = label.split(',');
      for (var p = 0; p < parts.length; p++) {
        var part = parts[p].trim();
        var m = part.match(/^([A-Za-z]{3})[A-Za-z]*\s*[–-]\s*([A-Za-z]{3})/);
        if (m) {
          var a = m[1].charAt(0).toUpperCase() + m[1].slice(1).toLowerCase();
          var b = m[2].charAt(0).toUpperCase() + m[2].slice(1).toLowerCase();
          var ai = DAY_ORDER.indexOf(a), bi = DAY_ORDER.indexOf(b);
          if (ai !== -1 && bi !== -1) {
            var d = ai;
            while (true) {
              openDays[DAY_ORDER[d]] = true;
              if (d === bi) break;
              d = (d + 1) % 7;
            }
          }
          continue;
        }
        var first = part ? part.split(/\s+/)[0].slice(0, 3) : '';
        first = first.charAt(0).toUpperCase() + first.slice(1).toLowerCase();
        if (DAY_ORDER.indexOf(first) !== -1) openDays[first] = true;
      }
    }
    var count = Object.keys(openDays).length;
    if (!count) return 'Varies by day';
    return count + ' days';
  }

  function loadGyms(callback) {
    fetch('gyms.json')
      .then(function (res) {
        if (!res.ok) throw new Error('Bad response');
        return res.json();
      })
      .then(callback)
      .catch(function () {
        var root = document.getElementById('gym-page') || document.getElementById('gym-cards');
        if (root) {
          root.innerHTML = '<p class="muted">Could not load gym details. Open <a href="index.html">the gym list</a> and try again.</p>';
        }
      });
  }

  function renderGym(root, g) {
    var phone = g.phone || '';
    var hours = g.hours || [];
    var highlights = g.highlights || [];
    var note = g.note || '';
    var mapsUrl = g.mapsUrl;
    var embedUrl = g.embedUrl;

    var callHero = phone
      ? '<a class="btn btn-primary" href="' + esc(telHref(phone)) + '">Call ' + esc(phone) + '</a>'
      : '<a class="btn btn-primary" target="_blank" rel="noopener" href="' + esc(mapsUrl) + '">Open in Google Maps</a>';
    var whatsappBtn = g.whatsappUrl
      ? '<a class="btn btn-whatsapp" target="_blank" rel="noopener" href="' + esc(g.whatsappUrl) + '">WhatsApp</a>'
      : '';
    var standaloneHref = 'websites/' + encodeURIComponent(g.slug) + '/';
    var standaloneBtn = '<a class="btn btn-ghost" href="' + esc(standaloneHref) + '">Standalone website</a>';
    var callContact = phone
      ? '<a class="btn btn-primary" href="' + esc(telHref(phone)) + '">Call the gym</a>'
      : '';
    var phoneBlock = phone
      ? '<a href="' + esc(telHref(phone)) + '">' + esc(phone) + '</a>'
      : '<span class="muted">Phone not listed online</span>';
    var noticeHtml = note ? '<div class="notice">' + esc(note) + '</div>' : '';

    var highlightsHtml = highlights.length
      ? '<div><h2>Services and facilities</h2><ul class="feature-list">' +
        highlights.map(function (h) { return '<li>' + esc(h) + '</li>'; }).join('') +
        '</ul></div>'
      : '<div><h2>Services and facilities</h2><p class="muted">This gym does not list its services online. Call or check Google Maps to ask about membership, equipment and classes.</p></div>';

    var hoursHtml;
    if (hours.length) {
      hoursHtml = '<table class="hours-table"><tbody>' +
        hours.map(function (row) {
          return '<tr><th>' + esc(row[0]) + '</th><td>' + esc(row[1]) + '</td></tr>';
        }).join('') +
        '</tbody></table>';
    } else {
      hoursHtml = '<table class="hours-table"><tbody><tr><th>Opening hours</th><td>Not listed</td></tr></tbody></table>';
      hoursHtml += '<p class="muted" style="margin-top:12px;">Call the gym or open Google Maps to check hours before you visit.</p>';
    }

    var socials = '';
    if (g.website) socials += '<a class="btn-social website" href="' + esc(g.website) + '" target="_blank" rel="noopener">Website</a>';
    if (g.pagesUrl) socials += '<a class="btn-social website" href="' + esc(g.pagesUrl) + '" target="_blank" rel="noopener">GitHub Pages Site</a>';
    if (g.repoUrl) socials += '<a class="btn-social website" href="' + esc(g.repoUrl) + '" target="_blank" rel="noopener">GitHub Repo</a>';
    if (g.instagram) socials += '<a class="btn-social instagram" href="' + esc(g.instagram) + '" target="_blank" rel="noopener">Instagram</a>';
    if (g.facebook) socials += '<a class="btn-social facebook" href="' + esc(g.facebook) + '" target="_blank" rel="noopener">Facebook</a>';
    var socialHtml = socials ? '<div class="social-row">' + socials + '</div>' : '';

    var mapFrame = embedUrl
      ? '<iframe title="Map of ' + esc(g.name) + '" loading="lazy" referrerpolicy="no-referrer-when-downgrade" src="' + esc(embedUrl) + '"></iframe>'
      : '';
    var mapHeroHtml = embedUrl ? '<section class="map-hero"><div class="container"><div class="map-box">' + mapFrame + '</div></div></section>' : '';
    var price = g.price || '';
    var repoCardLink = g.repoUrl
      ? '<p><a class="map-link" target="_blank" rel="noopener" href="' + esc(g.repoUrl) + '">View GitHub repository &rarr;</a></p>'
      : '';

    root.innerHTML =
      '<section class="hero"><div class="container hero-grid"><div>' +
        '<p class="eyebrow">Raipur gym · ' + esc(g.area) + '</p>' +
        '<h1>' + esc(g.name) + '</h1>' +
        '<p class="lead">' + esc(g.about) + '</p>' +
        '<div class="hero-actions">' + callHero + whatsappBtn +
          '<a class="btn btn-ghost" target="_blank" rel="noopener" href="' + esc(mapsUrl) + '">Get directions</a>' +
          standaloneBtn + '</div>' +
        '<div class="stats">' +
          '<div><strong>' + esc(g.rating) + '</strong><span>Google rating</span></div>' +
          '<div><strong>' + esc(g.reviews) + '</strong><span>Reviews</span></div>' +
          '<div><strong>' + esc(openDaysText(hours)) + '</strong><span>Opening days</span></div>' +
          '<div class="stat-price"><strong>' + esc(price || 'Not listed') + '</strong><span>Price range</span></div>' +
        '</div>' + noticeHtml +
      '</div>' +
      '<div class="hero-card"><div class="badge">' + esc(g.badge) + '</div>' +
        '<h3>' + esc(g.name) + '</h3><p>' + esc(g.address) + '</p><p>' + phoneBlock + '</p>' +
        '<p><a class="map-link" href="' + esc(standaloneHref) + '">Open standalone website &rarr;</a></p>' +
        repoCardLink +
        '<a class="map-link" target="_blank" rel="noopener" href="' + esc(mapsUrl) + '">Open in Google Maps</a></div>' +
      '</div></section>' +
      mapHeroHtml +

      '<section id="about" class="section"><div class="container two-col"><div>' +
        '<h2>About the gym</h2><p>' + esc(g.about) + '</p>' +
        '<p class="muted"><strong>Address:</strong> ' + esc(g.address) + '</p>' +
        '<p class="muted"><strong>Website status:</strong> ' + esc(g.status) + '</p>' +
        (price ? '<p class="muted"><strong>Price:</strong> ' + esc(price) + '</p>' : '') +
      '</div>' + highlightsHtml + '</div></section>' +

      '<section id="hours" class="section section-alt"><div class="container">' +
        '<h2>Opening hours</h2>' + hoursHtml +
        '<p class="muted" style="margin-top:18px;">Hours come from public listings and can change. Confirm with the gym before you visit.</p>' +
      '</div></section>' +

      '<section id="contact" class="section"><div class="container"><div>' +
        '<h2>Visit us</h2>' +
        '<p><strong>Address</strong><br/>' + esc(g.address) + '</p>' +
        '<p><strong>Phone</strong><br/>' + phoneBlock + '</p>' + socialHtml +
        '<div class="hero-actions" style="margin-top:24px; margin-bottom:0;">' + callContact + whatsappBtn +
          '<a class="btn btn-ghost" target="_blank" rel="noopener" href="' + esc(mapsUrl) + '">Directions</a>' +
          standaloneBtn +
          '<a class="btn btn-ghost" href="index.html">All gyms</a></div>' +
      '</div></div></section>';
  }

  function renderIndex(root, gyms) {
    root.innerHTML = gyms.map(function (g) {
      var badge = '';
      if (g.note && g.note.toLowerCase().indexOf('permanently') !== -1) {
        badge = '<span class="badge badge-muted">Permanently closed</span>';
      } else if (g.note && g.note.toLowerCase().indexOf('temporarily') !== -1) {
        badge = '<span class="badge badge-muted">Temporarily closed</span>';
      }
      var search = (g.name + ' ' + g.area + ' ' + g.address).toLowerCase();
      return '<a class="gym-card" href="websites/' + esc(g.slug) + '/" data-search="' + esc(search) + '">' +
        '<div class="top"><h3>' + esc(g.name) + '</h3><span class="rating">&#9733; ' + esc(g.rating) + '</span></div>' +
        '<p class="area">' + esc(g.area) + ' · ' + esc(g.reviews) + ' reviews</p>' +
        '<p class="addr">' + esc(g.address) + '</p>' + badge +
        '<span class="view">Open gym website &rarr;</span></a>';
    }).join('');

    var input = document.getElementById('gym-search');
    var countLine = document.getElementById('count-line');
    var noResults = document.getElementById('no-results');
    if (!input) return;
    var cards = Array.prototype.slice.call(root.querySelectorAll('.gym-card'));
    var total = cards.length;
    input.addEventListener('input', function () {
      var q = input.value.trim().toLowerCase();
      var shown = 0;
      cards.forEach(function (card) {
        var match = !q || card.getAttribute('data-search').indexOf(q) !== -1;
        card.style.display = match ? '' : 'none';
        if (match) shown++;
      });
      if (countLine) countLine.textContent = q ? ('Showing ' + shown + ' of ' + total + ' gyms') : ('Total: ' + total + ' gyms');
      if (noResults) noResults.style.display = shown === 0 ? 'block' : 'none';
    });
  }

  var gymRoot = document.getElementById('gym-page');
  var listRoot = document.getElementById('gym-cards');
  if (gymRoot) {
    var slug = gymRoot.getAttribute('data-slug');
    loadGyms(function (gyms) {
      var gym = gyms.filter(function (g) { return g.slug === slug; })[0];
      if (!gym) {
        gymRoot.innerHTML = '<section class="section"><div class="container"><h2>Gym not found</h2><p class="muted">Go back to <a href="index.html">all Raipur gyms</a>.</p></div></section>';
        return;
      }
      document.title = gym.name + ' | Gym in ' + gym.area + ', Raipur';
      renderGym(gymRoot, gym);
    });
  } else if (listRoot) {
    loadGyms(function (gyms) { renderIndex(listRoot, gyms); });
  }
})();
