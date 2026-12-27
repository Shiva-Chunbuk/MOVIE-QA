const $ = id => document.getElementById(id);
const movies = new Map();
let art, geminiReady;
const featured = ['interstellar', 'inception', 'the-martian', 'dune'];
const firstRow = ['dune', 'andhadhun', 'inception', 'inside-out', 'parasite', 'the-martian', '3-idiots', 'knives-out', 'coco', 'interstellar', 'rrr', 'mad-max-fury-road'];
let current = 0, savedOnly = false, genre = '', filters = {}, request = 0, timer;
const saved = new Set();
const onlineId = id => /^Q\d+$/.test(id);
const escapeText = text => String(text).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');

const paths = {
  search:'M21 21l-5-5 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
  save:'M6 21V5q0-2 2-2h8q2 0 2 2v16l-6-4z',
  chat:'M9 17H5q-2 0-2-2V6q0-2 2-2h14q2 0 2 2v9q0 2-2 2h-4l-6 4z M8 10.5h.1m3.9 0h.1m3.9 0h.1',
  filter:'M3 7h11m4 0h3M3 17h3m4 0h11M18 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M10 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  chart:'M4 20V9m8 11V4m8 16v-7', plus:'M12 5v14M5 12h14', check:'m4 12 5 5L20 6',
  left:'m15 6-6 6 6 6', right:'m9 6 6 6-6 6', x:'m6 6 12 12M6 18 18 6', send:'M12 20V4m-7 7 7-7 7 7'
};
const icon = name => '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + paths[name] + '"/></svg>';
document.querySelectorAll('[data-icon]').forEach(el => el.outerHTML = icon(el.dataset.icon));

async function api(path, data) {
  const options = data && {method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data)};
  const response = await fetch(path, options);
  if (!response.ok) throw Error('Could not complete that request. Check the input and try again.');
  return response.json();
}
function notify(text) {
  ($('modal').open ? $('modal') : document.body).append($('toast'));
  $('toast').hidden = false;
  $('toast').textContent = text;
  clearTimeout(timer);
  timer = setTimeout(() => $('toast').hidden = true, 2300);
}
window.addEventListener('unhandledrejection', event => notify(event.reason.message));

const runtime = m => m.minutes ? Math.floor(m.minutes / 60) + 'h ' + m.minutes % 60 + 'm' : '';
const metadata = m => escapeText([m.year, runtime(m), m.language].filter(Boolean).join(' · '));
const credit = m => `<a href="${escapeText(m.url)}" target="_blank" rel="noopener noreferrer">${escapeText(m.title)} ↗</a>`;
function poster(m) {
  const image = art.has(m.id) ? `<img loading="lazy" alt="" src="art/${m.id}.jpg">` : '';
  const hue = (m.year || Number(m.id.slice(1))) * 41 % 360;
  return `<span class="poster" aria-hidden="true" style="--h:${hue}"><strong>${escapeText(m.title)}</strong>${image}</span>`;
}
const watchLabel = id => saved.has(id) ? icon('check') + ' In watchlist' : icon('plus') + ' Watchlist';
const options = (values, active) => values.map(v => '<option' + (v === active ? ' selected' : '') + '>' + escapeText(v) + '</option>').join('');
document.addEventListener('error', e => { if (e.target.matches?.('.poster img')) e.target.remove(); }, true);

function spotlight(index) {
  current = (index + featured.length) % featured.length;
  const m = movies.get(featured[current]);
  const wide = 'wide-' + m.id;
  $('feature').classList.toggle('no-art', !art.has(wide));
  $('feature').style.setProperty('--art', art.has(wide) ? `url("art/${wide}.jpg")` : 'none');
  $('name').textContent = m.title;
  $('meta').textContent = [m.year, runtime(m), m.genres.slice(0, 2).join(' / ')].join('   •   ');
  $('overview').textContent = m.overview;
  $('save').innerHTML = watchLabel(m.id);
  $('dots').innerHTML = featured.map((id, i) => '<button data-index="' + i + '" aria-label="Show ' +
    movies.get(id).title + '" aria-pressed="' + (i === current) + '"></button>').join('');
}

function render() {
  $('discover').setAttribute('aria-pressed', !savedOnly);
  $('watchlist').setAttribute('aria-pressed', savedOnly);
  $('total').textContent = saved.size || '';
  $('feature').hidden = savedOnly;
  $('heading').textContent = savedOnly ? 'My watchlist' : 'Explore movies';
  const choices = ['All', 'Sci-Fi', 'Drama', 'Thriller', 'Comedy', 'Action', 'Animation', 'Romance'];
  if (genre && !choices.includes(genre)) choices.push(genre);
  $('genres').innerHTML = choices.map(g => '<button data-genre="' + escapeText(g) + '" aria-pressed="' +
    (g === (genre || 'All')) + '">' + escapeText(g) + '</button>').join('');
  $('filterCount').textContent = Object.values(filters).filter(Boolean).length || '';
  const list = [...movies.values()].filter(m =>
    (savedOnly ? saved.has(m.id) : !onlineId(m.id)) && (!genre || m.genres.includes(genre)) &&
    (!filters.language || filters.language === m.language) && (!filters.mood || m.moods.includes(filters.mood)) &&
    (!filters.duration || (m.minutes && m.minutes < Number(filters.duration))));
  $('grid').innerHTML = list.map(m => {
    const label = saved.has(m.id) ? 'Remove from watchlist' : 'Add to watchlist';
    return `<article>
      <button class="movie" data-film="${m.id}">${poster(m)}
        <strong>${escapeText(m.title)}</strong><span>${escapeText([m.year, m.genres[0]].filter(Boolean).join(' · '))}</span></button>
      <button class="bookmark" data-save="${m.id}" aria-pressed="${saved.has(m.id)}"
        aria-label="${label} — ${escapeText(m.title)}" title="${label}">${icon('save')}</button>
    </article>`;
  }).join('');
  $('empty').hidden = list.length > 0;
  $('empty').textContent = savedOnly && !saved.size ? 'Save a movie with the bookmark on its poster.' : 'No matches. Try another genre or clear your filters.';
}
function toggle(id) {
  if (saved.has(id)) saved.delete(id); else saved.add(id);
  try { localStorage.setItem('movieqa-list', JSON.stringify([...saved].map(key => onlineId(key) ? movies.get(key) : key))); }
  catch { notify('Watchlist changes will last for this session only.'); }
  $('save').innerHTML = watchLabel(featured[current]);
  if ($('detailSave')) $('detailSave').innerHTML = watchLabel(id);
  render();
}

function openPanel(content) {
  request++;
  $('panel').innerHTML = content;
  if (!$('modal').open) $('modal').showModal();
  $('modal').scrollTop = 0;
}
function showFilters() {
  const distinct = key => [...new Set([...movies.values()].filter(m => savedOnly ? saved.has(m.id) : !onlineId(m.id))
    .flatMap(m => m[key]).filter(Boolean))].sort();
  const field = (name, values, active) => '<label>' + name + '<select name="' + name.toLowerCase() +
    '"><option value="">All</option>' + options(values, active) + '</select></label>';
  openPanel('<h2>Filters</h2><form id="choices">' + field('Genre', distinct('genres'), genre) +
    field('Language', distinct('language'), filters.language) + field('Mood', distinct('moods'), filters.mood) +
    '<label>Runtime<select name="duration"><option value="">Any length</option>' +
    [90,120,150,180].map(n => '<option value="' + n + '"' + (filters.duration == n ? ' selected' : '') + '>Under ' + n + ' min</option>').join('') +
    '</select></label><div class="actions"><button class="gold">Apply filters</button><button type="button" id="reset">Clear all</button></div></form>');
  $('reset').onclick = () => { genre = ''; filters = {}; render(); $('modal').close(); };
  $('choices').onsubmit = event => {
    event.preventDefault();
    ({genre, ...filters} = Object.fromEntries(new FormData(event.target)));
    render();
    $('modal').close();
  };
}

function miniList(list) {
  return list.map(m => `<button class="mini" data-film="${m.id}">${poster(m)}
    <span><strong>${escapeText(m.title)}</strong><small>${m.description ? escapeText(m.description) : metadata(m)}</small></span>
    ${icon('right')}</button>`).join('');
}
function askForm(id) {
  const samples = id ? ['Who directed it?', 'Show the cast', 'Similar movies'] :
    ['A dream within a dream', 'Thrillers under 90 minutes', 'Interstellar jaisi movies'];
  const hint = id ? 'Ask about this movie…' : 'Movie title, scene or question…';
  return `<form id="query">
    <input id="question" aria-label="Movie question" autocomplete="off" required maxlength="420" placeholder="${hint}">
    <button class="gold" aria-label="Ask">${icon('send')}</button></form>
    ${id ? '' : '<label class="online"><input type="checkbox" id="online" checked>Search Wikipedia and Wikidata on submit</label>'}
    ${geminiReady ? '<label class="online"><input type="checkbox" id="gemini">Ask Gemini · Send this question and film context to Google</label>' : ''}
    ${geminiReady && id ? '<textarea id="snippets" aria-label="Reviews to share with Google" placeholder="Optional reviews to send to Google · 6 lines, up to 700 characters each" maxlength="4200" rows="3" hidden></textarea>' : ''}
    <div class="chips">${samples.map(s => `<button data-prompt="${s}">${s}</button>`).join('')}</div>
    <div id="answer" aria-live="polite"></div><div id="results"></div>`;
}
function connectSearch(id) {
  const input = $('question');
  input.focus({preventScroll:true});
  if ($('gemini')) $('gemini').onchange = event => {
    if (id) $('snippets').hidden = !event.target.checked;
    else $('online').disabled = event.target.checked;
  };
  let debounce;
  input.oninput = () => {
    clearTimeout(debounce);
    const ticket = ++request;
    $('answer').replaceChildren();
    $('results').replaceChildren();
    if (!input.value.trim() || id) return;
    debounce = setTimeout(async () => {
      const hits = await api('/search?limit=6&q=' + encodeURIComponent(input.value));
      if (ticket === request) $('results').innerHTML = miniList(hits);
    }, 150);
  };
  $('query').onsubmit = async event => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question) return;
    clearTimeout(debounce);
    const ticket = ++request;
    const gemini = $('gemini')?.checked;
    $('answer').textContent = gemini ? 'Asking Gemini…' : 'Searching…';
    $('results').replaceChildren();
    let reply;
    try {
      reply = await api('/ask', {question, movie_id: id, online: !gemini && $('online')?.checked,
        gemini, review_text: gemini ? $('snippets')?.value : undefined});
    }
    catch (error) {
      if (ticket === request) $('answer').textContent = 'Search unavailable. Please try again.';
      return;
    }
    if (ticket !== request) return;
    const films = reply.matches || reply.sources.map(source => movies.get(source.id));
    $('answer').textContent = [reply.notice, reply.answer].filter(Boolean).join('\n');
    $('results').innerHTML = miniList(films.filter(m => m.id !== id)) +
      (films.length ? '<div class="sources">Sources · ' + films.map(credit).join(' · ') + '</div>' : '');
  };
}
function search() {
  openPanel('<h2>Find a movie</h2><p>Enter a title and press Enter. Add a year to narrow down remakes.</p>' + askForm());
  connectSearch();
}
async function details(id) {
  if (onlineId(id)) openPanel('<h2>Loading film details…</h2><p>Checking Wikidata</p>');
  const ticket = ++request;
  let data;
  try { data = await api('/movies/' + id); }
  catch (error) {
    if (ticket !== request) return;
    if (!onlineId(id)) throw error;
    openPanel(`<h2>Details unavailable</h2><p>Try again later or <a href="https://www.wikidata.org/wiki/${id}" target="_blank" rel="noopener noreferrer">view the source ↗</a>.</p>`);
    return;
  }
  if (ticket !== request) return;
  const {movie:m, similar} = data;
  movies.set(id, m);
  openPanel(`<div class="details">${poster(m)}<div><h2>${escapeText(m.title)}</h2>
    <small>${metadata(m)}</small><p>${escapeText(m.overview)}</p>
    <div class="tools"><button data-save="${id}" id="detailSave">${watchLabel(id)}</button>
    <button id="pair">Compare</button><button id="review">Reviews</button></div></div></div>
    ${askForm(id)}<section id="related"><h3>More like this</h3>${miniList(similar)}
    <div class="sources">Film details · ${credit(m)}</div></section>`);
  connectSearch(id);
  $('pair').onclick = () => compare(id);
  $('review').onclick = () => reviews(escapeText(m.title));
}

function compare(first = 'interstellar') {
  const sorted = [...movies.values()].sort((a,b) => a.title.localeCompare(b.title));
  const select = (side, active) => '<select aria-label="' + side + ' movie" id="' + side + '">' +
    sorted.map(m => '<option value="' + m.id + '"' + (active === m.id ? ' selected' : '') + '>' + escapeText(m.title) + '</option>').join('') + '</select>';
  openPanel('<h2>Compare movies</h2><div class="pair">' + select('first', first) + select('second', first === 'inception' ? 'dune' : 'inception') +
    '</div><div id="versus"></div><div id="answer" aria-live="polite"></div>');
  async function update() {
    const ticket = ++request;
    const films = [movies.get($('first').value), movies.get($('second').value)];
    $('versus').innerHTML = films.map(m => '<div>' + poster(m) + '<strong>' + credit(m) +
      '</strong><p>' + metadata(m) + '</p>' + escapeText(m.director) + '<br>' + escapeText(m.genres.join(', ')) + '</div>').join('');
    const reply = await api('/compare?first=' + films[0].id + '&second=' + films[1].id);
    if (ticket === request) $('answer').textContent = reply.answer.split('\n').pop();
  }
  $('first').onchange = $('second').onchange = update;
  update();
}
function reviews(title = '') {
  openPanel('<h2>Review analysis</h2><p>Paste one review per line' + (title ? ' for ' + title : '') +
    '. This word-based estimate uses only the text you enter. It may miss sarcasm.</p>' +
    '<form id="entries"><textarea required aria-label="Reviews" placeholder="Paste reviews here…" rows="5"></textarea>' +
    '<button class="gold">Analyze reviews</button></form><div id="scores" aria-live="polite"></div>');
  $('entries').onsubmit = async event => {
    event.preventDefault();
    const entries = event.target.querySelector('textarea').value.split('\n').filter(t => t.trim()).map(text => ({text}));
    if (!entries.length) return notify('Enter at least one review.');
    const ticket = ++request;
    const {total, counts} = await api('/reviews', entries);
    if (ticket !== request) return;
    $('scores').innerHTML = Object.entries(counts).map(([label,n]) => '<div>' + label +
      '<progress max="' + total + '" value="' + n + '"></progress>' + n + ' / ' + total + '</div>').join('');
  };
}

document.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button) return;
  const d = button.dataset;
  if (d.film) details(d.film);
  if (d.save) toggle(d.save);
  if (d.genre) { genre = d.genre === 'All' ? '' : d.genre; render(); }
  if (d.index) spotlight(Number(d.index));
  if (d.prompt) { $('question').value = button.textContent; $('query').requestSubmit(); }
});
$('modal').querySelector('.close').onclick = () => $('modal').close();
$('modal').onclose = () => {
  if ($('modal').open) return;
  request++;
  $('panel').replaceChildren();
};
$('modal').onclick = e => { if (e.target === $('modal')) $('modal').close(); };
document.addEventListener('keydown', e => {
  if (e.key === '/' && !$('modal').open) { e.preventDefault(); search(); }
});

async function init() {
  const {movies: data, art: images, gemini} = await api('/catalog');
  art = new Set(images);
  geminiReady = gemini;
  data.sort((a,b) => (firstRow.indexOf(a.id) + 1 || 99) - (firstRow.indexOf(b.id) + 1 || 99));
  for (const m of data) movies.set(m.id, m);
  try {
    for (const entry of JSON.parse(localStorage.getItem('movieqa-list') || '[]')) {
      if (onlineId(entry.id)) movies.set(entry.id, entry);
      if (movies.has(entry.id || entry)) saved.add(entry.id || entry);
    }
  } catch {}
  $('find').onclick = search;
  $('prev').onclick = () => spotlight(current - 1);
  $('next').onclick = () => spotlight(current + 1);
  $('ask').onclick = () => details(featured[current]);
  $('save').onclick = () => toggle(featured[current]);
  $('compare').onclick = () => compare();
  $('reviews').onclick = () => reviews();
  $('filters').onclick = showFilters;
  $('discover').onclick = $('watchlist').onclick = e => {
    savedOnly = e.currentTarget.id === 'watchlist';
    genre = ''; filters = {}; render();
    window.scrollTo(0, 0);
  };
  spotlight(0);
  render();
}
init();
