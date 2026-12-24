/* ═══════════════════════════════════════════════════════════
   HUGUETTE — app.js
   ═══════════════════════════════════════════════════════════ */

// ── Avatar pixel art : Huguette (24×24, données ARGB) ─────
// Chaque entrée est un uint32 0xAARRGGBB (alpha=0 → transparent).
// Sprite dessiné par l'utilisateur, rendu pixel par pixel.

const REDUCED_MOTION = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const AVATAR_W = 24;
const AVATAR_H = 24;

const AVATAR_DATA = [
  0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0xff7c848b,0xff808489,0xff7e898d,0xff7d838a,0xff7f8487,0xff7c848b,0xff7e8489,0xff7a8289,0xff7e868d,0xff7a848b,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,
  0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0xff64727e,0xffc3d0d8,0xffc6d1d9,0xffd2e2e9,0xffd8e3eb,0xffadb6bf,0xffaab4be,0xffabb6be,0xffb1bac3,0xffd5e1eb,0xffd6e2ec,0xff6e7e85,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,
  0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0xff777f86,0xff758187,0xffc4ced8,0xffc0ccd6,0xffd0e1ea,0xffcee0e7,0xffafb9c3,0xffa7b6bf,0xffa8b6c2,0xffa4b2be,0xffd1e2eb,0xffd5e7ee,0xff78818a,0xff7f848d,0xff788289,0x00000000,0x00000000,0x00000000,0x00000000,
  0x00000000,0x00000000,0x00000000,0x00000000,0xff7a8087,0xffbecbd3,0xffbac6d0,0xffc4d0da,0xffd3e5ec,0xffb7c2ca,0xffb6bfc9,0xffb4c4cb,0xffbbcbd1,0xffbcccd2,0xffbeced5,0xffbeced5,0xffd3e4ed,0xffd1e4eb,0xffcee1e9,0xffc4d1d9,0xff79858b,0x00000000,0x00000000,0x00000000,
  0x00000000,0x00000000,0x00000000,0xff7b838a,0xffa8b4be,0xffcedeeb,0xffd1e2eb,0xffd2e5ed,0xffb8c4ce,0xffb8c3cb,0xffc7d7de,0xffa5b3bf,0xffbdd0d5,0xffd6e6ed,0xffd1e2eb,0xffd0e1ea,0xffbeced4,0xffcddfe6,0xffd0e1ea,0xffc5d7de,0xffc3d3da,0xff7e868d,0x00000000,0x00000000,
  0x00000000,0x00000000,0xff7c838c,0xffaab6c0,0xffcfe2ea,0xffc3ced6,0xffbecdd6,0xffd3e4ed,0xffd4e3ec,0xffd0e1ea,0xffa2b2be,0xff7b818c,0xffbdcdd4,0xffbdcdd4,0xffbdcdd4,0xffd1e2eb,0xffd2e5ec,0xffbeced5,0xffbacad1,0xffd6e2ec,0xffc4d4db,0xff7a8289,0x00000000,0x00000000,
  0x00000000,0x00000000,0xff7c838c,0xffaab6c2,0xffc5d5dc,0xffbed0d7,0xffbacbd4,0xffbecbd3,0xffd2e3ec,0xffa6b2bc,0xff78818a,0xff6090de,0xffa5b3bf,0xffc2d2d9,0xffbdd0d8,0xffaab6c2,0xffbdd0d7,0xffc8d7e0,0xffc5d3df,0xffa0a9b6,0xffc3d2db,0xffb4c4cb,0xff777e87,0x00000000,
  0x00000000,0x00000000,0xff78818a,0xffc1d0d9,0xffc2cfd7,0xffa5b3bf,0xffa8b4be,0xffcddde3,0xffa5b3bf,0xff77828a,0xff6495e1,0xff88bef5,0xff757d84,0xffaab4be,0xffa7b3bd,0xff768087,0xffa6b0ba,0xffc8d7e0,0xffc1d4dc,0xffa1a9b6,0xffa4acb9,0xffc1d4dc,0xff778389,0x00000000,
  0x00000000,0xff747e85,0xffabb7c3,0xffc1ced6,0xffabb4c1,0xffacb5c3,0xffacb5c2,0xff7d868f,0xff7b848e,0xff5e8fdd,0xff8bc2f5,0xff8cc1f4,0xff618ed8,0xff707e95,0xff76848a,0xff6290de,0xff7a818a,0xffa2b4bf,0xffc9d8e1,0xffc7d3dd,0xff9fa6b5,0xffa6b1b9,0xff7b828b,0x00000000,
  0x00000000,0xff7a8289,0xffa8b7c0,0xffc0cfd8,0xffa9b4c2,0xffa4b4c1,0xffafbdc9,0xff757b86,0xff757e87,0xff6a9bdf,0xff6696de,0xff5f8ddb,0xff5e8fd9,0xff728398,0xff727a87,0xff6393db,0xff77808a,0xffaab8c4,0xffc1d0d9,0xffbfced7,0xffa3abb8,0xff9da8b6,0xff7b828b,0x00000000,
  0x00000000,0xff7a868c,0xffa4b4c1,0xffa6b3c1,0xffabb9c5,0xff1f2849,0xff212a4c,0xff263256,0xff232e4e,0xff252e4f,0xff85bcf5,0xff8fc1f5,0xff8fc5f4,0xff1f2849,0xff272e55,0xff1f2b4d,0xff232c4d,0xff202a48,0xffc2d1da,0xffbbced3,0xffb8cad1,0xffa1adb9,0xff7a818a,0x00000000,
  0x00000000,0xff7b8488,0xffa6b4c0,0xff7d8690,0xff232d4f,0xffacc3dd,0xffd0e0ec,0xffb9c4c8,0xffb3bec2,0xffadcbe4,0xff252e54,0xff88bef3,0xff242e50,0xffb0cbe6,0xffb5c1c5,0xffb8c3c7,0xffa4b4ba,0xffaec4dd,0xff242f4f,0xff212c4c,0xff7f8590,0xffa3b3bf,0xff767d86,0x00000000,
  0x00000000,0xff7d828b,0xff7d858c,0xff6b9fe2,0xff20294a,0xffc1dbec,0xffd0e3f2,0xffa9c7e2,0xff667389,0xffb4cfe9,0xff202447,0xff242d52,0xff232c4d,0xffb4cfe4,0xffb5cfe7,0xff637188,0xffb7d2e7,0xffc5dff0,0xff222b4c,0xff73a8eb,0xff6699e2,0xffa0b1be,0xff7b828b,0x00000000,
  0x00000000,0xff7a818a,0xff7e8491,0xff89bdf2,0xff252f51,0xffb0c9e3,0xffaccae5,0xffb1cce6,0xff607283,0xffb4cee6,0xff212a4b,0xff6c9cde,0xff222b4c,0xffb6d4e7,0xffb3cde5,0xff69768c,0xffb3d0e5,0xffbed6ea,0xff242d4f,0xff5a85ce,0xff91c1f5,0xffa4b4c0,0xff78818a,0x00000000,
  0x00000000,0xff79878d,0xffa7b8c5,0xff5f93e0,0xff202c4e,0xff212c4c,0xffb7cee8,0xffb2cbe5,0xffb2cfe4,0xff202a48,0xff6690db,0xff78adf0,0xff73a1e1,0xff212b4d,0xffaecbe6,0xffb9d4e9,0xffb4d1e6,0xff24284b,0xff212a4f,0xff6293e1,0xff6597e3,0xffa5b5c2,0xff7c838c,0x00000000,
  0x00000000,0xff798089,0xffd5e5ec,0xff7c838c,0xff20294a,0xff70a2ea,0xff242e50,0xff222b4c,0xff222a4f,0xff6597df,0xff8bbff4,0xff8ec0f4,0xff8abef3,0xff5e90dc,0xff232f51,0xff242d4e,0xff222b4d,0xff6da2eb,0xff232c4d,0xff7a838d,0xff7b828b,0xffafc0c9,0xffcad6e0,0xff787e85,
  0x00000000,0xff7d878e,0xffd4e5ee,0xff7c868d,0xff364058,0xff7ea3df,0xff6d9ce0,0xff72a6e9,0xff699fe0,0xff8ac0f7,0xff92bffc,0xff92befd,0xff8dbbfb,0xff6595d5,0xff689de0,0xff70a3e1,0xff6da4e9,0xff89afe9,0xff343952,0xff778089,0xff7a8289,0xffb0c0cc,0xffc4d3dc,0xff757e88,
  0xff7e868d,0xffbfcfd5,0xffd4e6ed,0xffa4b6c1,0xff7c8589,0xff242f4f,0xff4f72a4,0xff6fa2e8,0xff8fc3f2,0xff8bc2f5,0xff8cc0f5,0xff8fc1f5,0xff90c1f3,0xff8abef3,0xff5d8edc,0xff8dbff4,0xff73a8e7,0xff222a4f,0xff7d848d,0xff7b838a,0xff798188,0xffaebeca,0xffc6d5de,0xff79858b,
  0xff7b868a,0xffbbcdd4,0xff9dacb5,0xffbdccd5,0xff7a8289,0xff798188,0xff788294,0xff242d4e,0xff6ea2e9,0xff8bbdf1,0xff91c0f4,0xff8dbff3,0xff8ec0f4,0xff95c4f7,0xff85bef1,0xff72a6ec,0xff222c4e,0xff7d828b,0xff7b858c,0xff7d8487,0xffadb9c5,0xffc1d2db,0xffabb9c5,0xff7a818a,
  0x00000000,0xff777e87,0xffa3b1bd,0xff7e848f,0xffa7b2c0,0xff7c848b,0xff7a8289,0xff7d848d,0xff242a4d,0xff232c4e,0xff6495df,0xff6192de,0xff6192dc,0xff172756,0xff252e53,0xff253056,0xff212b4d,0xff7d838a,0xff7a818a,0xffa8b4c0,0xff798089,0xffa3b3bf,0xff7c828d,0x00000000,
  0x00000000,0x00000000,0xff7c848b,0x00000000,0xff79828c,0xff78818a,0xff7a8293,0xff273055,0xff4a5dc0,0xff2a418d,0xff6690db,0xff6093dc,0xff5f92db,0xff132756,0xff262e53,0xff354a9c,0xff4761bb,0xff242c51,0xff80898d,0xff79838a,0xff7a8289,0xff737c80,0x00000000,0x00000000,
  0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0xff253050,0xff192761,0xff4d63c3,0xff4b61c0,0xff4d66c4,0xff2e3c88,0xff2c3b8a,0xff2d418e,0xff596ec9,0xff4d63c2,0xff4b63c3,0xff4d63c3,0xff5066c5,0xff242d4e,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,
  0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,0xff232e4e,0xff1b2860,0xff4d65c5,0xff38489b,0xff4e68c6,0xff4f63c2,0xff4f62c3,0xff5162c3,0xff4b5ebf,0xff4960c3,0xff4054ac,0xff4f62c3,0xff5167c7,0xff242e50,0x00000000,0x00000000,0x00000000,0x00000000,0x00000000,
  0x00000000,0x00000000,0x00000000,0x00000000,0xff20294a,0xff4f61c6,0xff4b5db8,0xff3f53aa,0xff495fbf,0xff4c65c5,0xff4d60c3,0xff4f64c7,0xff4c62c2,0xff4f65c5,0xff5065c8,0xff2b3d90,0xff5467c8,0xff4e64c4,0xff4557b0,0xff212a4c,0x00000000,0x00000000,0x00000000,0x00000000,
];

function drawAvatar() {
  const canvas = document.getElementById('avatar-canvas');
  const ctx = canvas.getContext('2d');
  const PX = 4;

  ctx.clearRect(0, 0, canvas.width, canvas.height);

  for (let y = 0; y < AVATAR_H; y++) {
    for (let x = 0; x < AVATAR_W; x++) {
      const v = AVATAR_DATA[y * AVATAR_W + x];
      if (((v >>> 24) & 0xff) === 0) continue;
      const b = (v >>> 16) & 0xff;
      const g = (v >>> 8)  & 0xff;
      const r =  v         & 0xff;
      ctx.fillStyle = `rgb(${r},${g},${b})`;
      ctx.fillRect(x * PX, y * PX, PX, PX);
    }
  }
}

// ── Dialogues Huguette ────────────────────────────────────

const DIALOGUES = {
  idle:   "Bonjour ! Quel livre puis-je vous dénicher aujourd'hui ? Tapez un titre ou un auteur.",
  search: "Je fouille mes registres… Un instant, je vous prie.",
  found:  (n) => `Voici ce que j'ai trouvé : ${n} livre${n > 1 ? 's' : ''}. Lequel vous convient ?`,
  none:   "Toutes mes excuses, je n'ai rien trouvé dans les archives pour cette requête.",
  dl_ok:  "Très bien ! Je m'en occupe. Vous le retrouverez dans l'onglet Demandes.",
  ready:  (title) => `«\u00a0${title}\u00a0» est prêt ! Il vous attend dans l'onglet Demandes.`,
  status: "Voici où en sont les demandes. Un livre prêt se récupère avec le bouton bleu.",
  popular_wait: "Je consulte le registre des emprunts…",
  popular_you: "J'ai regardé vos étagères : voici ce qui devrait vous plaire.",
  popular_top: "Voici les ouvrages que l'on me réclame le plus en ce moment.",
};

// Effet machine à écrire (style Pokémon)
let _typeTimer = null;

function setDialogue(text) {
  const el     = document.getElementById('dialogue-text');
  const arrow  = document.getElementById('dialogue-arrow');
  if (_typeTimer) clearInterval(_typeTimer);

  if (REDUCED_MOTION) {
    el.textContent = text;
    if (arrow) arrow.style.opacity = '1';
    return;
  }

  el.textContent = '';
  if (arrow) arrow.style.opacity = '0';

  let i = 0;
  _typeTimer = setInterval(() => {
    if (i >= text.length) {
      clearInterval(_typeTimer);
      _typeTimer = null;
      if (arrow) arrow.style.opacity = '1';
      return;
    }
    el.textContent += text[i++];
  }, 22);
}

// ── Toast ─────────────────────────────────────────────────

let _toastTimer = null;

// Avec onTap, le message reste plus longtemps et se touche.
function showToast(msg, type = 'info', onTap = null) {
  const el = document.getElementById('toast');
  const hide = () => { el.className = 'toast'; el.onclick = null; el.tabIndex = -1; };
  el.textContent = msg;
  el.className = `toast show toast-${type}${onTap ? ' toast-tap' : ''}`;
  el.onclick = onTap && (() => { hide(); onTap(); });
  el.tabIndex = onTap ? 0 : -1;
  clearTimeout(_toastTimer);
  _toastTimer = setTimeout(hide, onTap ? 12000 : 3500);
}

// ── Utilitaires ───────────────────────────────────────────

function formatBytes(b) {
  if (!b) return '?';
  if (b < 1024)        return b + ' o';
  if (b < 1024 ** 2)   return (b / 1024).toFixed(0) + ' Ko';
  if (b < 1024 ** 3)   return (b / 1024 ** 2).toFixed(1) + ' Mo';
  return (b / 1024 ** 3).toFixed(2) + ' Go';
}

function detectFormat(title) {
  const t = title.toLowerCase();
  if (t.includes('epub')) return 'EPUB';
  if (t.includes('pdf'))  return 'PDF';
  if (t.includes('mobi') || t.includes('azw')) return 'MOBI';
  if (t.includes('djvu')) return 'DJVU';
  return 'EBOOK';
}

function flavorText(result) {
  const { seeders, size } = result;
  let quality = '';
  if (size > 50 * 1024 * 1024) quality = 'Édition enrichie, probablement illustrée. ';
  if (size < 500 * 1024 && size > 0) quality = 'Édition légère — idéale pour lecture mobile. ';

  if (seeders >= 20) return quality + 'Ouvrage très demandé en ce moment — acquisition rapide assurée.';
  if (seeders >= 10) return quality + "Bonne circulation, vous recevrez l'exemplaire rapidement.";
  if (seeders >= 5)  return quality + 'Disponibilité correcte. Je vous le recommande.';
  if (seeders >= 2)  return quality + 'Quelques exemplaires disponibles — ne tardez pas trop.';
  if (seeders === 1) return quality + 'Un seul lecteur partage cet exemplaire. Rare et précieux.';
  return quality + "Aucun semeur actif. L'acquisition pourrait prendre du temps, voire échouer.";
}

// ── API ───────────────────────────────────────────────────

async function apiSearch(q) {
  const r = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
  if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || r.statusText); }
  return r.json();
}

async function apiDownload(guid, title) {
  const r = await fetch('/api/download', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ guid, title }),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || r.statusText);
  if (!data.success) throw new Error('qBittorrent a refusé la requête');
}

async function apiDescribe(id) {
  const r = await fetch(`/api/search/${encodeURIComponent(id)}`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

async function apiStatus() {
  const r = await fetch('/api/status');
  if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || r.statusText); }
  return r.json();
}

async function apiHealth() {
  try { const r = await fetch('/api/health'); return r.ok; } catch { return false; }
}

async function apiConfig() {
  try { const r = await fetch('/api/config'); return r.ok ? r.json() : {}; } catch { return {}; }
}

// ── Résultats de recherche (un livre, une ou plusieurs éditions) ──

const DESCRIBE_AHEAD = 10; // livres sans fiche complétés d'office après une recherche

let _lastResults = [];
let _searchId    = 0;      // une nouvelle recherche interrompt les compléments de la précédente
let _sortMode    = null;   // null = pas de tri actif
let _sortDir     = 'desc'; // 'desc' | 'asc'

// Comparateurs base (ordre décroissant "naturel"), sur l'édition proposée d'office
const SORTERS_DESC = {
  seeders: (a, b) => b.editions[0].seeders - a.editions[0].seeders,
  size:    (a, b) => b.editions[0].size - a.editions[0].size,
  title:   (a, b) => a.title.localeCompare(b.title, 'fr', { sensitivity: 'base' }),
  year:    (a, b) => (b.year || b.editions[0].pub_year || 0) - (a.year || a.editions[0].pub_year || 0),
};

function applySortAndRender() {
  const results = [..._lastResults];
  if (_sortMode && SORTERS_DESC[_sortMode]) {
    const cmp = SORTERS_DESC[_sortMode];
    results.sort(_sortDir === 'asc' ? (a, b) => cmp(b, a) : cmp);
  }
  document.getElementById('results-count').textContent =
    `${results.length} LIVRE${results.length !== 1 ? 'S' : ''}`;
  document.getElementById('results-grid').replaceChildren(...results.map((book) => {
    book.card = buildCard(book);
    return book.card;
  }));
}

function refreshCard(book) {
  const card = buildCard(book);
  if (book.card) book.card.replaceWith(card);
  book.card = card;
}

// Va chercher la fiche d'un livre que la recherche n'a pas reconnu
function describeBook(book) {
  if (!book.incomplete) return Promise.resolve();
  book.describing ??= apiDescribe(book.editions[0].id).then((details) => {
    const twin = _lastResults.find((b) => b !== book && b.key === details.key);
    if (twin && _sheetBook !== book) {
      // C'était une autre édition d'un livre déjà affiché.
      twin.editions.push(...book.editions);
      _lastResults = _lastResults.filter((b) => b !== book);
      applySortAndRender();
      return;
    }
    Object.assign(book, details);
    refreshCard(book);
    if (_sheetBook === book) fillSheet(book);
  }).catch(() => {
    book.incomplete = false; // le livre reste empruntable sans fiche
    if (_sheetBook === book) fillSheet(book);
  });
  return book.describing;
}

async function describeResults(searchId) {
  for (const book of _lastResults.filter((b) => b.incomplete).slice(0, DESCRIBE_AHEAD)) {
    if (searchId !== _searchId) return;
    await describeBook(book);
  }
}

// Cycle tri-état pour un bouton de tri (desc → asc → désactivé)
function cycleSortBtn(btn, allBtns, onSort) {
  const prev = btn.dataset.dir || '';
  // Réinitialise tous les boutons du groupe
  allBtns.forEach((b) => { delete b.dataset.dir; });

  if (prev === '') {
    btn.dataset.dir = 'desc';
  } else if (prev === 'desc') {
    btn.dataset.dir = 'asc';
  }
  // Si prev === 'asc' on ne remet pas dir → désactivé
  onSort(btn.dataset.dir || null);
}

// ── Suivi des demandes ────────────────────────────────────

let _lastTorrents = [];
let _lastRendered = '';
let _dlSortMode   = 'date';
let _dlSortDir    = 'desc';

const DL_SORTERS_DESC = {
  date:     (a, b) => (b.added_on || 0) - (a.added_on || 0),
  name:     (a, b) => a.title.localeCompare(b.title, 'fr', { sensitivity: 'base' }),
  progress: (a, b) => (b.progress || 0) - (a.progress || 0),
};

// Étape atteinte (sur STEPS), titre et explication affichés au lecteur
const SLOW = 90; // secondes : un livre arrive d'ordinaire en 30 s
const LATER = "Vous pouvez fermer cette page : il vous attendra dans l'onglet Demandes.";
const STEPS = ['Demandé', 'Reçu', 'Prêt'];
const STAGES = {
  checking:    { step: 0, title: 'Déjà demandé', text: () => 'Je regarde où en est ce livre…' },
  requested:   {
    step: 0,
    title: "C'est demandé !",
    text: (t) => (t.age > SLOW
      ? `Aucun exemplaire n'est libre pour l'instant. L'attente peut durer quelques heures, parfois plusieurs jours. ${LATER}`
      : "Vous n'avez rien à faire : le livre arrive, en général en moins d'une minute."),
  },
  downloading: { step: 0, title: 'Il arrive…', text: (t) => `Copie en cours : ${Math.floor(t.progress * 100)} %.${t.age > SLOW ? ` ${LATER}` : ''}` },
  arriving:    {
    step: 1,
    title: 'Bien reçu !',
    text: (t) => (t.age > SLOW ? `Le rangement prend plus de temps que d'habitude. ${LATER}` : 'Je le range en rayon, encore quelques secondes…'),
  },
  review:      { step: 1, title: 'Bien reçu !', text: () => `Il doit être vérifié avant d'être mis en rayon. ${LATER}` },
  downloaded:  { step: 1, title: 'Bien reçu', text: () => "Je ne le retrouve pas en rayon. Il y est peut-être sous un autre titre : cherchez-le dans la librairie." },
  bundle:      { step: 1, title: 'Lot bien reçu', text: () => 'Ses livres apparaissent un par un dans la librairie.' },
  available:   { step: 2, title: 'Votre livre est prêt !', text: () => 'Touchez «\u00a0Récupérer le livre\u00a0», puis «\u00a0Télécharger\u00a0» sous sa couverture.' },
  error:       { step: 0, title: "La copie a échoué", text: () => 'Essayez une autre édition de ce livre, ou réessayez plus tard.', error: true },
};

function stageOf(t) {
  return STAGES[t.bundle && ['arriving', 'downloaded'].includes(t.stage) ? 'bundle' : t.stage];
}

// Où aller chercher le livre : sa page, ou la librairie quand on ne sait pas mieux
function pickupLink(t) {
  const stage = stageOf(t);
  if (t.book_url) return { url: t.book_url, label: 'RECUPERER LE LIVRE' };
  if (_libraryUrl && (stage === STAGES.bundle || stage === STAGES.downloaded)) return { url: _libraryUrl, label: 'OUVRIR LA LIBRAIRIE' };
  return null;
}

function buildSteps(stage) {
  return STEPS.map((name, i) => {
    const step = el('li', i <= stage.step ? 'done' : '', name);
    if (i === stage.step) step.setAttribute('aria-current', 'step');
    return step;
  });
}

// ── Demandes faites sur cet appareil ──────────────────────
// Huguette n'a pas de comptes : le navigateur retient ce qui a été demandé ici,
// pour prévenir le lecteur quand son livre est prêt.

const MINE_KEY = 'huguette.demandes';
let _libraryUrl = '';
let _mine = loadMine(); // { id, title, at, state: 'waiting' | 'ready' | 'seen' }

function loadMine() {
  try {
    const saved = JSON.parse(localStorage.getItem(MINE_KEY));
    return Array.isArray(saved) ? saved : [];
  } catch { return []; }
}

function saveMine() {
  try { localStorage.setItem(MINE_KEY, JSON.stringify(_mine.slice(-100))); } catch { /* navigation privée */ }
  const ready = _mine.filter((m) => m.state === 'ready').length;
  const count = document.getElementById('nav-count');
  count.hidden = !ready;
  count.textContent = `${ready} PRET${ready > 1 ? 'S' : ''}`;
}

function rememberMine(id, title) {
  _mine = [..._mine.filter((m) => m.id !== id), { id, title, at: Date.now(), state: 'waiting' }];
  saveMine();
}

function markSeen(id) {
  const seen = _mine.filter((m) => m.state === 'ready' && (!id || m.id === id));
  if (!seen.length) return;
  seen.forEach((m) => { m.state = 'seen'; });
  saveMine();
}

// Appelé à chaque lecture du suivi
function noticeArrivals(torrents) {
  const arrived = _mine.filter((m) => m.state === 'waiting' && torrents.some((t) => t.hash === m.id && t.stage === 'available'));
  if (!arrived.length) return;
  arrived.forEach((m) => { m.state = 'ready'; });
  saveMine();
  if (!document.getElementById('panel-downloads').hidden) { markSeen(); return; }
  const others = arrived.filter((m) => m.id !== _trackedId);
  if (_trackedId) markSeen(_trackedId); // la fiche ouverte l'annonce déjà
  if (!others.length) return;
  const { title } = others[others.length - 1];
  setDialogue(DIALOGUES.ready(title));
  showToast(`«\u00a0${title}\u00a0» est prêt. Touchez pour le récupérer.`, 'success', showDownloads);
}

function readLink({ url, label }) {
  const link = el('a', 'btn-lire', label);
  link.href = url;
  link.target = '_blank';
  link.rel = 'noopener';
  return link;
}

function buildDownload(t) {
  const stage = stageOf(t);
  const item = el('div', 'dl-item');
  const cover = el('div', 'dl-cover');
  cover.append(buildCover(t));

  const steps = el('ol', 'dl-steps');
  steps.append(...buildSteps(stage));

  const body = el('div', 'dl-body');
  body.append(el('div', 'dl-item-name', t.title));
  if (t.author) body.append(el('div', 'dl-author', t.author));
  body.append(steps);
  if (t.stage === 'downloading') {
    const wrap = el('div', 'dl-progress-wrap');
    const bar = el('div', 'dl-progress-bar');
    bar.style.width = `${(t.progress * 100).toFixed(0)}%`;
    wrap.append(bar);
    body.append(wrap);
  }
  body.append(el('p', stage.error ? 'dl-stage dl-stage-error' : 'dl-stage', stage === STAGES.available ? 'Prêt à récupérer' : stage.text(t)));
  if (t.added_on) {
    body.append(el('p', 'dl-date', `Demandé le ${new Date(t.added_on * 1000).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' })}`));
  }
  const pickup = pickupLink(t);
  if (pickup) body.append(readLink({ ...pickup, label: t.book_url ? 'RECUPERER' : 'LIBRAIRIE' }));
  item.append(cover, body);
  return item;
}

function renderDownloads(torrents) {
  _lastTorrents = torrents;
  const sorted = [...torrents];
  if (_dlSortMode && DL_SORTERS_DESC[_dlSortMode]) {
    const cmp = DL_SORTERS_DESC[_dlSortMode];
    sorted.sort(_dlSortDir === 'asc' ? (a, b) => cmp(b, a) : cmp);
  }
  // Rien de neuf : on ne touche pas à la page, relue toutes les 5 secondes.
  const state = JSON.stringify(sorted.map((t) => [t.hash, t.stage, t.title, t.cover, t.book_url, t.progress, t.age > SLOW]));
  if (state === _lastRendered) return;
  _lastRendered = state;
  const ids = new Set(_mine.map((m) => m.id));
  const here = sorted.filter((t) => ids.has(t.hash));
  const others = sorted.filter((t) => !ids.has(t.hash));
  const rows = here.length
    ? [el('h2', 'dl-group', 'Vos demandes'), ...here.map(buildDownload),
      ...(others.length ? [el('h2', 'dl-group', 'Toutes les autres demandes'), ...others.map(buildDownload)] : [])]
    : others.map(buildDownload);
  document.getElementById('dl-list').replaceChildren(
    ...(rows.length ? rows : [el('p', 'dl-empty', "Aucune demande pour le moment. Cherchez un livre, puis touchez «\u00a0Emprunter\u00a0».")]),
  );
}

// ── Coups de cœur ─────────────────────────────────────────

let _popular     = null;      // dernière réponse de /api/popular
let _popularList = 'for_you'; // 'for_you' | 'top'
let _shelf       = '';        // rayon filtré, '' = tous
let _sheetBook   = null;

async function apiPopular() {
  const r = await fetch('/api/popular');
  if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || r.statusText); }
  return r.json();
}

async function apiBorrow(id) {
  const r = await fetch(`/api/popular/${id}/download`, { method: 'POST' });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || r.statusText);
  if (!data.success) throw new Error('qBittorrent a refusé la requête');
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function formatRating(book) {
  return book.rating ? `★ ${book.rating.toLocaleString('fr-FR', { maximumFractionDigits: 1 })}` : '';
}

// Couverture, ou reliure dessinée quand aucune image n'existe
function buildCover(book) {
  const blank = () => {
    const cover = el('span', 'cover cover-blank');
    cover.append(el('span', 'cover-blank-title', book.title), el('span', 'cover-blank-author', book.author));
    return cover;
  };
  if (!book.cover) return blank();
  const img = el('img', 'cover');
  img.src = book.cover;
  img.alt = '';
  img.loading = 'lazy';
  img.width = 480;
  img.height = 720;
  img.addEventListener('error', () => img.replaceWith(blank()), { once: true });
  return img;
}

function buildCard(book, rank = 0) {
  const card = el('button', 'cover-card');
  const frame = el('span', 'cover-frame');
  frame.append(buildCover(book));
  if (rank) frame.append(el('span', 'cover-rank', String(rank)));
  if (book.owned) frame.append(el('span', 'cover-owned', '✓ EN RAYON'));
  else if (book.requested || (book.editions || []).some((e) => e.requested)) frame.append(el('span', 'cover-owned', '✓ DEMANDE'));
  card.append(frame, el('span', 'cover-title', book.title));
  if (book.author) card.append(el('span', 'cover-author', book.author));
  const editions = (book.editions || []).length;
  const meta = [formatRating(book), book.shelf, editions > 1 ? `${editions} éditions` : ''].filter(Boolean).join(' · ');
  if (meta) card.append(el('span', 'cover-meta', meta));
  card.addEventListener('click', () => openSheet(book));
  return card;
}

function renderPopular() {
  const books = _popular[_popularList];
  document.querySelectorAll('[data-list]').forEach((b) => {
    b.setAttribute('aria-pressed', String(b.dataset.list === _popularList));
    if (b.dataset.list === 'for_you') b.hidden = !_popular.library_size;
  });

  const counts = new Map();
  books.forEach((b) => b.shelves.forEach((s) => counts.set(s, (counts.get(s) || 0) + 1)));
  if (!counts.has(_shelf)) _shelf = '';
  const chips = document.getElementById('shelf-chips');
  chips.replaceChildren(...['', ...[...counts.keys()].sort((a, b) => counts.get(b) - counts.get(a))].map((shelf) => {
    const chip = el('button', 'sort-btn', shelf || 'Tous');
    chip.setAttribute('aria-pressed', String(shelf === _shelf));
    chip.addEventListener('click', () => { _shelf = shelf; renderPopular(); });
    return chip;
  }));

  const note = document.getElementById('popular-note');
  note.hidden = !_popular.building;
  note.textContent = `Huguette garnit encore les rayons (${_popular.done} livres sur ${_popular.total || '?'}). Revenez dans quelques minutes pour la sélection complète.`;

  const shown = books.filter((b) => !_shelf || b.shelves.includes(_shelf));
  const rank = (book) => (_popularList === 'top' ? books.indexOf(book) + 1 : 0);
  document.getElementById('cover-grid').replaceChildren(...shown.map((book) => buildCard(book, rank(book))));
}

async function onShowPopular() {
  setDialogue(DIALOGUES.popular_wait);
  const grid = document.getElementById('cover-grid');
  if (!_popular) grid.replaceChildren(...Array.from({ length: 6 }, () => el('div', 'cover-skeleton')));
  try {
    _popular = await apiPopular();
    if (!_popular.for_you.length) _popularList = 'top';
    renderPopular();
    setDialogue(_popularList === 'top' ? DIALOGUES.popular_top : DIALOGUES.popular_you);
  } catch (err) {
    if (!_popular) grid.replaceChildren();
    setDialogue(`Erreur : ${err.message}`);
    showToast(err.message, 'error');
  }
}

// ── Fiche d'un livre (recherche et coups de cœur) ─────────

let _sheetEdition = null; // édition choisie, pour un livre venu de la recherche
let _trackedId    = null; // demande suivie dans la fiche ouverte

// Demande à suivre : l'édition choisie, ou celle du classement
function requestedId(book) {
  if (_sheetEdition) return _sheetEdition.requested ? _sheetEdition.id : null;
  return book.owned ? null : book.requested || null;
}

function sheetTorrent(book) {
  const known = _lastTorrents.find((t) => t.hash === _trackedId);
  if (known) return known;
  // qBittorrent met un instant à connaître une demande toute neuve.
  const mine = _mine.find((m) => m.id === _trackedId);
  const age = mine ? (Date.now() - mine.at) / 1000 : 0;
  return { stage: mine ? 'requested' : 'checking', title: book.title, progress: 0, age };
}

function fillTracking(book) {
  _trackedId = requestedId(book);
  const tracking = _trackedId !== null;
  document.getElementById('sheet-track').hidden = !tracking;
  document.getElementById('sheet-continue').hidden = !tracking;
  document.getElementById('sheet-borrow').hidden = tracking || (book.owned && !_sheetEdition);
  const hint = document.getElementById('sheet-hint');
  const read = document.getElementById('sheet-read');
  let pickup = book.book_url ? { url: book.book_url, label: 'RECUPERER LE LIVRE' } : null;

  if (tracking) {
    const torrent = sheetTorrent(book);
    const stage = stageOf(torrent);
    pickup = pickupLink(torrent);
    const title = document.getElementById('track-title');
    if (title.textContent !== stage.title) title.textContent = stage.title; // relu à voix haute seulement s'il change
    document.getElementById('track-steps').replaceChildren(...buildSteps(stage));
    document.getElementById('track-text').textContent = stage.text(torrent);
    // Résumé et édition n'aident plus ; changer d'édition reste utile si celle-ci n'arrive pas.
    const stuck = stage.error || (stage.step < 2 && torrent.age > SLOW);
    document.getElementById('sheet-editions').hidden = !stuck || (book.editions || []).length < 2;
    ['sheet-reason', 'sheet-synopsis', 'sheet-release'].forEach((id) => { document.getElementById(id).hidden = true; });
    hint.textContent = '';
    if (torrent.stage === 'available') markSeen(_trackedId);
  } else if (book.owned) {
    hint.textContent = '';
  } else {
    hint.textContent = _sheetEdition && !_sheetEdition.seeders
      ? "Délai incertain : personne ne partage cet exemplaire en ce moment."
      : "Prêt en une minute environ. Vous le téléchargerez ensuite depuis la librairie.";
  }
  hint.hidden = !hint.textContent;
  read.hidden = !pickup;
  if (pickup) { read.href = pickup.url; read.textContent = pickup.label; }
}

function editionLabel(edition) {
  return [
    detectFormat(edition.release),
    formatBytes(edition.size),
    `🌱 ${edition.seeders}`,
    edition.foreign ? 'langue étrangère' : '',
    edition.bundle ? 'lot de plusieurs livres' : '',
    edition.requested ? 'déjà demandée' : '',
  ].filter(Boolean).join(' · ');
}

function renderEditions(book) {
  const box = document.getElementById('sheet-editions');
  const editions = book.editions || [];
  box.hidden = editions.length < 2;
  box.querySelectorAll('label').forEach((label) => label.remove());
  if (box.hidden) return;
  box.append(...editions.map((edition) => {
    const label = el('label', 'sheet-edition');
    const radio = el('input');
    radio.type = 'radio';
    radio.name = 'edition';
    radio.checked = edition === _sheetEdition;
    radio.addEventListener('change', () => {
      _sheetEdition = edition;
      fillSheet(book);
      box.querySelector('input:checked').focus(); // la liste vient d'être redessinée
    });
    label.append(radio, el('span', '', editionLabel(edition)));
    return label;
  }));
}

function fillSheet(book) {
  const set = (id, text) => {
    const node = document.getElementById(id);
    node.textContent = text;
    node.hidden = !text;
  };
  const edition = _sheetEdition;
  const release = edition ? edition.release : book.release;
  document.getElementById('sheet-cover').replaceChildren(buildCover(book));
  set('sheet-title', book.title);
  set('sheet-author', book.author);
  set('sheet-rating', book.rating ? `${formatRating(book)} (${book.rating_count} avis)` : '');
  set('sheet-reason', book.owned && edition ? 'Ce livre est déjà en rayon.' : edition ? flavorText(edition) : book.reason);
  set('sheet-synopsis', book.synopsis || (book.incomplete ? 'Huguette cherche la fiche de cet ouvrage…' : 'Pas de résumé pour cet ouvrage.'));
  set('sheet-release', `Édition proposée : ${release}`);

  const tags = [
    book.shelf,
    book.year || (edition && edition.pub_year),
    detectFormat(release),
    formatBytes(edition ? edition.size : book.size),
    edition ? (edition.bundle && 'Lot de plusieurs livres') : `${book.readers.toLocaleString('fr-FR')} emprunts`,
    edition && edition.foreign && 'Langue étrangère',
  ];
  document.getElementById('sheet-tags').replaceChildren(
    ...tags.filter(Boolean).map((t) => el('span', 'sheet-tag', String(t))),
  );
  renderEditions(book);
  fillTracking(book);
  refreshBorrowButton();
}

function openSheet(book) {
  _sheetBook = book;
  _sheetEdition = book.editions
    ? (!book.owned && book.editions.find((e) => e.requested)) || book.editions[0]
    : null;
  document.getElementById('sheet-error').hidden = true;
  fillSheet(book);
  describeBook(book);

  const sheet = document.getElementById('book-sheet');
  sheet.showModal();
  sheet.querySelector('.sheet-scroll').scrollTop = 0;
  if (_trackedId) pollStatus();
  // Le bouton « retour » du téléphone ferme la fiche au lieu de quitter la page.
  history.pushState({ sheet: true }, '');
}

function refreshBorrowButton() {
  const btn = document.getElementById('sheet-borrow');
  btn.disabled = false;
  // Une autre édition d'un livre déjà en rayon reste empruntable, sans voler la vedette au bouton bleu.
  btn.textContent = _sheetBook.owned ? 'REDEMANDER' : 'EMPRUNTER';
  btn.classList.toggle('btn-discret', _sheetBook.owned);
}

async function onBorrow() {
  const book = _sheetBook;
  const edition = _sheetEdition;
  const btn = document.getElementById('sheet-borrow');
  const error = document.getElementById('sheet-error');
  btn.disabled = true;
  btn.textContent = '…';
  error.hidden = true;
  try {
    if (edition) {
      await apiDownload(edition.id, edition.release);
      edition.requested = true;
      refreshCard(book);
    } else {
      await apiBorrow(book.id);
      book.requested = book.id;
      renderPopular();
    }
    rememberMine(edition ? edition.id : book.id, book.title);
    setDialogue(DIALOGUES.dl_ok);
    const sheet = document.getElementById('book-sheet');
    if (_sheetBook === book && sheet.open) {
      // La fiche reste ouverte et suit le livre jusqu'à son arrivée.
      fillSheet(book);
      sheet.querySelector('.sheet-scroll').scrollTop = 0;
      document.getElementById('track-title').focus({ preventScroll: true });
    }
    pollStatus();
  } catch (err) {
    if (_sheetBook !== book || !document.getElementById('book-sheet').open) { showToast(`Erreur : ${err.message}`, 'error'); return; }
    // La fiche passe au-dessus du toast : l'erreur s'affiche dedans.
    error.textContent = err.message;
    error.hidden = false;
    refreshBorrowButton();
  }
}

function initPopular() {
  document.getElementById('tab-popular').addEventListener('click', () => {
    switchTab('popular');
    onShowPopular();
  });
  document.querySelectorAll('[data-list]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (!_popular) return;
      _popularList = btn.dataset.list;
      renderPopular();
      setDialogue(_popularList === 'top' ? DIALOGUES.popular_top : DIALOGUES.popular_you);
    });
  });

  const sheet = document.getElementById('book-sheet');
  document.getElementById('sheet-close').addEventListener('click', () => sheet.close());
  document.getElementById('sheet-borrow').addEventListener('click', onBorrow);
  sheet.addEventListener('click', (e) => { if (e.target === sheet) sheet.close(); });
  document.getElementById('sheet-continue').addEventListener('click', () => sheet.close());
  sheet.addEventListener('close', () => { _trackedId = null; });
  sheet.addEventListener('close', () => { if (history.state && history.state.sheet) history.back(); });
  window.addEventListener('popstate', () => { if (sheet.open) sheet.close(); });
}

// ── Handlers ─────────────────────────────────────────────

async function onSearch() {
  const q = document.getElementById('search-input').value.trim();
  if (!q) return;

  const btn = document.getElementById('search-btn');
  btn.disabled = true;
  setDialogue(DIALOGUES.search);
  document.getElementById('empty-state').hidden = true;

  const searchId = ++_searchId;
  document.getElementById('results-count').textContent = '';
  document.getElementById('results-grid').replaceChildren(...Array.from({ length: 6 }, () => el('div', 'cover-skeleton')));
  document.getElementById('results-area').hidden = false;

  try {
    const data    = await apiSearch(q);
    const results = data.results || [];

    if (!results.length) {
      _lastResults = [];
      document.getElementById('results-area').hidden = true;
      setDialogue(DIALOGUES.none);
      document.getElementById('empty-state').hidden = false;
    } else {
      _lastResults = results;
      setDialogue(DIALOGUES.found(results.length));
      applySortAndRender();
      describeResults(searchId);
    }
  } catch (err) {
    setDialogue(`Erreur : ${err.message}`);
    showToast(err.message, 'error');
    document.getElementById('results-area').hidden = true;
  } finally {
    btn.disabled = false;
  }
}

// ── Lecture du suivi ──────────────────────────────────────
// Rapprochée quand le lecteur regarde un livre arriver, espacée sinon.

let _pollTimer = null;
let _pollId    = 0;

function pollDelay() {
  if (_trackedId) return 3000;
  if (!document.getElementById('panel-downloads').hidden) return 5000;
  const waiting = _mine.filter((m) => m.state === 'waiting');
  if (!waiting.length) return 0;
  return waiting.some((m) => Date.now() - m.at < 5 * 60000) ? 5000 : 60000;
}

async function pollStatus() {
  clearTimeout(_pollTimer);
  const id = ++_pollId; // une lecture plus récente remplace celle-ci
  if (document.hidden) return; // reprise au retour au premier plan
  try {
    const { torrents = [] } = await apiStatus();
    if (id !== _pollId) return;
    renderDownloads(torrents);
    noticeArrivals(torrents);
    if (_trackedId && _sheetBook) fillTracking(_sheetBook);
  } catch (err) {
    if (id !== _pollId) return;
    if (!document.getElementById('panel-downloads').hidden) showToast(`Erreur status : ${err.message}`, 'error');
  }
  const delay = pollDelay();
  if (delay) _pollTimer = setTimeout(pollStatus, delay);
}

document.addEventListener('visibilitychange', () => {
  if (!document.hidden && pollDelay()) pollStatus();
});

// ── Tabs ──────────────────────────────────────────────────

function switchTab(name) {
  document.querySelectorAll('.tab-panel').forEach((el) => { el.hidden = true; });
  document.querySelectorAll('.nav-btn').forEach((b)  => { b.classList.remove('active'); });
  document.getElementById(`panel-${name}`).hidden = false;
  document.getElementById(`tab-${name}`).classList.add('active');

  if (name === 'downloads') {
    markSeen();
    pollStatus();
  }
}

function showDownloads() {
  const sheet = document.getElementById('book-sheet');
  if (sheet.open) sheet.close();
  switchTab('downloads');
  setDialogue(DIALOGUES.status);
  window.scrollTo(0, 0);
}

// ── Health ────────────────────────────────────────────────

async function checkHealth() {
  const dot   = document.getElementById('status-dot');
  const label = document.getElementById('status-label');
  const ok    = await apiHealth();
  dot.className   = ok ? 'status-dot online' : 'status-dot offline';
  label.textContent = ok ? 'EN LIGNE' : 'HORS LIGNE';
}

// ── Init ──────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  drawAvatar();
  checkHealth();

  initPopular();

  apiConfig().then(({ library_url, popular }) => {
    document.getElementById('tab-popular').hidden = !popular;
    if (library_url) {
      _libraryUrl = library_url;
      const btn = document.getElementById('btn-library');
      btn.href   = library_url;
      btn.hidden = false;
    }
  });

  document.addEventListener('keydown', (e) => {
    const tag = (e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea') {
      if (e.key === 'Escape') { e.target.value = ''; e.target.blur(); }
      return;
    }
    if (e.key === '/') { e.preventDefault(); document.getElementById('search-input').focus(); }
  });

  document.getElementById('search-btn').addEventListener('click', onSearch);
  document.getElementById('search-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') onSearch();
  });
  document.getElementById('tab-search').addEventListener('click', () => {
    switchTab('search');
    const msg = _lastResults.length > 0
      ? DIALOGUES.found(_lastResults.length)
      : DIALOGUES.idle;
    setDialogue(msg);
  });

  document.getElementById('tab-downloads').addEventListener('click', showDownloads);

  saveMine(); // pastille « prêt » laissée par une visite précédente
  if (pollDelay()) pollStatus();

  // Tri des résultats de recherche (tri-état par bouton)
  const searchSortBtns = [...document.querySelectorAll('[data-sort]')];
  searchSortBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      cycleSortBtn(btn, searchSortBtns, (dir) => {
        _sortMode = dir ? btn.dataset.sort : null;
        _sortDir  = dir || 'desc';
        if (_lastResults.length) applySortAndRender();
      });
    });
  });

  // Tri des téléchargements (tri-état par bouton)
  const dlBtns = [
    { el: document.getElementById('dl-sort-date'),     mode: 'date' },
    { el: document.getElementById('dl-sort-name'),     mode: 'name' },
    { el: document.getElementById('dl-sort-progress'), mode: 'progress' },
  ];
  const dlEls = dlBtns.map((b) => b.el);
  dlBtns.forEach(({ el, mode }) => {
    el.addEventListener('click', () => {
      cycleSortBtn(el, dlEls, (dir) => {
        _dlSortMode = dir ? mode : null;
        _dlSortDir  = dir || 'desc';
        if (_lastTorrents.length) renderDownloads(_lastTorrents);
      });
    });
  });
});
