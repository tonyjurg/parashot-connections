'use strict';

const $ = id => document.getElementById(id);
const grid = $('grid');
const cache = new Map();
const labels = {rare:'Rare', seq:'Sequences', jaccard:'Jaccard', cosine:'TF-IDF', crossref:'Crossref'};
const colors = ['#edf4ef','#cfebe1','#9ed8c9','#62baa9','#349787','#197568','#10554f','#073530'];
const state = {a:18, b:21, method:'rare', length:4};
let data, values, stops, geometry, version = 0, expanded = false;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function json(name) {
  const response = await fetch(name + '.json');
  if (!response.ok) throw Error(name + ' unavailable');
  return response.json();
}

function loadReading(i) {
  const book = data.books[data.parts[i].book];
  if (!cache.has(book)) {
    cache.set(book, json(book).catch(error => {
      cache.delete(book);
      throw error;
    }));
  }
  return cache.get(book).then(readings => readings[i]);
}

function metric(method = state.method) {
  return method === 'seq' ? 'seq' + state.length : method;
}

function name(i) {
  return data.parts[i].name;
}

function format(x, method = state.method) {
  return ['cosine','jaccard'].includes(method) ? x.toFixed(3) : String(x);
}

function ranked(i) {
  return values[i].map((score,j) => ({score,j})).filter(item => item.j !== i)
    .sort((x,y) => y.score - x.score || x.j - y.j);
}

function restore() {
  const params = new URLSearchParams(location.hash.slice(1));
  const read = key => {
    const n = Number(params.get(key));
    return Number.isInteger(n) && n >= 1 && n <= 54 ? n - 1 : undefined;
  };
  const method = params.get('m') || 'rare';
  state.method = Object.hasOwn(labels, method) ? method : 'rare';
  state.length = [3,4,5,6].includes(+params.get('n')) ? +params.get('n') : 4;
  state.a = read('a') ?? 18;
  state.b = read('b') ?? -1;
  render();
}

function render() {
  const {a,method,length} = state;
  values = data.scores[metric()];
  if (a === state.b || state.b < 0) state.b = ranked(a)[0].j;
  const b = state.b;
  history.replaceState(null, '', '#a=' + (a+1) + '&b=' + (b+1) + '&m=' + method + '&n=' + length);
  $('a').value = a;
  $('b').value = b;
  for (const option of $('b').options) option.disabled = Number(option.value) === a;
  $('method').value = method;
  $('length').value = length;
  $('lengthControl').hidden = method !== 'seq';
  $('pair').textContent = name(a) + ' × ' + name(b);
  $('metrics').replaceChildren();
  for (const [key,label] of Object.entries(labels)) {
    const button = el('button', label);
    button.append(el('strong',format(data.scores[metric(key)][a][b], key)));
    button.setAttribute('aria-pressed', key === method);
    button.onclick = () => { state.method = key; render(); };
    $('metrics').append(button);
  }
  $('description').textContent = {
    rare:'Distinct shared lemmas found at most ' + data.rare + ' times in the Torah. Rarest first.',
    seq:'Shared sequences of ' + length + ' consecutive lemmas within a verse. Each distinct sequence counts once.',
    jaccard:'Shared lemma types divided by all distinct types in these two readings. Each type counts equally.',
    cosine:'Similarity of the two TF-IDF vectors. Lemmas are ordered by their contribution to the score.',
    crossref:'Verse pairs linked by ETCBC Parallels, counted once per pair. Highest edge scores first.'
  }[method];
  const sorted = values.flat().filter(x => x !== null).sort((a,b) => a-b);
  const max = sorted.at(-1), min = sorted[0];
  // Square-root spacing keeps lower counts visible; discretize for a matching key.
  stops = colors.map((_,i) => min + (max-min) * (i / colors.length) ** 2);
  $('min').textContent = format(min);
  $('max').textContent = format(max);
  $('legend').textContent = 'Rows × columns in Torah order · gaps between books · darker = higher · square-root scale · diagonal omitted';
  draw();
  ranking();
  evidence(++version);
}

function ranking() {
  const {a,b} = state;
  $('top').textContent = 'Closest to ' + name(a);
  $('more').textContent = expanded ? 'Show top 5' : 'Show all 53';
  $('ranking').replaceChildren();
  const results = ranked(a);
  for (const {j,score} of results.slice(0,expanded ? 53 : 5)) {
    const button = el('button', (j+1) + '. ' + name(j));
    const bar = el('i');
    bar.style.width = (100 * score / (results[0].score || 1)) + '%';
    button.append(bar,el('span',format(score)));
    button.setAttribute('aria-current',j === b);
    button.onclick = () => choose(a,j);
    const li = el('li');
    li.append(button);
    $('ranking').append(li);
  }
}

function draw() {
  const size = grid.clientWidth;
  if (!size) return;
  const dpr = window.devicePixelRatio || 1;
  grid.width = grid.height = Math.round(size*dpr);
  const ctx = grid.getContext('2d');
  ctx.scale(dpr,dpr);
  const pad = 24, space = size-pad-3;
  const gap = Math.min(6, space/54);
  const cell = (space-gap*(data.books.length-1))/54;
  const pixel = (n,book) => Math.round((pad+n*cell+book*gap)*dpr)/dpr;
  const cells = data.parts.map((part,i) => ({
    start:pixel(i,part.book), end:pixel(i+1,part.book)
  }));
  geometry = {cells};
  for (let i=0; i<54; i++) {
    for (let j=0; j<54; j++) {
      const score = values[i][j];
      ctx.fillStyle = i === j ? '#fff' : colors[stops.findLastIndex(v => v <= score)];
      const x = cells[j], y = cells[i];
      ctx.fillRect(x.start,y.start,x.end-x.start,y.end-y.start);
    }
  }
  ctx.textAlign = 'center';
  ctx.font = '600 ' + (size < 380 ? 10 : 12) + 'px system-ui';
  const x = cells[state.b], y = cells[state.a];
  const width = x.end-x.start, height = y.end-y.start;
  ctx.strokeStyle = '#a64b13';
  ctx.lineWidth = 1;
  for (const [index,book] of data.books.entries()) {
    const start = cells[data.parts.findIndex(p => p.book === index)].start;
    const end = cells[data.parts.findLastIndex(p => p.book === index)].end;
    const center = (start+end)/2;
    ctx.fillStyle = '#385e57';
    ctx.fillText(book,center,15);
    ctx.save();
    ctx.translate(15,center);
    ctx.rotate(-Math.PI/2);
    ctx.fillText(book,0,0);
    ctx.restore();
    ctx.strokeRect(start,y.start,end-start,height);
    ctx.strokeRect(x.start,start,width,end-start);
  }
  ctx.fillStyle = '#e98531';
  ctx.fillRect(x.start,y.start,width,height);
  ctx.strokeStyle = 'white';
  ctx.lineWidth = 1;
  ctx.strokeRect(x.start,y.start,width,height);
}

function coords(event) {
  if (!geometry) return;
  const rect = grid.getBoundingClientRect();
  const {cells} = geometry;
  const x = event.clientX-rect.left, y = event.clientY-rect.top;
  const hit = p => cells.findIndex(cell => p >= cell.start && p < cell.end);
  const a = hit(y), b = hit(x);
  if (a<0 || b<0 || a===b) return;
  return {a,b,x,y};
}

function choose(a,b) {
  state.a = a;
  state.b = b;
  $('tip').hidden = true;
  render();
  if (matchMedia('(max-width:1000px)').matches) {
    document.querySelector('.compare').scrollIntoView({block:'start'});
  }
}

function indexReading(reading, n) {
  const index = new Map();
  reading.forEach(([,words],v) => {
    for (let k=0; k<=words.length-n; k++) {
      const key = words.slice(k,k+n).map(word => word[0]).join(',');
      if (!index.has(key)) index.set(key,[]);
      index.get(key).push([v,k]);
    }
  });
  return index;
}

function matches(a,b,left,right) {
  const {method,length} = state;
  if (method === 'crossref') {
    const links = data.links[Math.min(a,b)+'-'+Math.max(a,b)] || [];
    return links.map(([x,y,score]) => {
      const [i,j] = a < b ? [x,y] : [y,x];
      return {label:left[i][0]+' ↔ '+right[j][0]+' · ETCBC score '+score, hits:[[[i]],[[j]]]};
    });
  }
  const n = method === 'seq' ? length : 1;
  const A = indexReading(left,n), B = indexReading(right,n);
  const weight = (id,hits) => (1 + Math.log(hits.length)) * data.idf[id];
  const norm = map => Math.sqrt([...map].reduce((s,[id,hits]) => s + weight(id,hits)**2,0));
  const divisor = method === 'cosine' ? norm(A)*norm(B) : 1;
  const list = [];
  for (const [key,hits] of A) {
    if (!B.has(key)) continue;
    const other = B.get(key);
    const entries = key.split(',').map(i => data.lexicon[i]);
    const [code,hebrew,gloss,count] = entries[0];
    if (method === 'rare' && count > data.rare) continue;
    let label = hebrew + ' · ' + gloss + ' (' + code + ')';
    let rank = -count;
    if (method === 'cosine') {
      rank = weight(key,hits)*weight(key,other)/divisor;
      label += ' · +' + rank.toFixed(5);
    } else if (method === 'seq') {
      rank = -entries.reduce((s,e) => s+Math.log(e[3]),0);
      label = '\u2067' + entries.map(e => e[1]).join(' ') + '\u2069 · ' + entries.map(e => e[2]).join(' / ');
    } else {
      label += ' · ' + count + ' in Torah';
    }
    list.push({label,rank,hits:[hits,other],n,entries});
  }
  return list.sort((x,y) => y.rank-x.rank);
}

function stepper(index,total,unit,change) {
  const row = el('div', undefined, 'stepper');
  row.append(el('span',unit+' '+(index+1)+' of '+total));
  if (total > 1) {
    for (const delta of [-1,1]) {
      const button = el('button',delta < 0 ? '←' : '→');
      button.setAttribute('aria-label',(delta<0?'Previous ':'Next ')+unit.toLowerCase());
      button.onclick = () => change((total+index+delta)%total);
      row.append(button);
    }
  }
  return row;
}

function renderVerse(text,words,start,n) {
  const glosses = $('show-glosses').checked;
  const levels = ['sentence','clause','phrase'].map((kind,index) => ({kind,index:index+3}))
    .filter(({kind}) => $('show-'+kind+'s').checked);
  text.replaceChildren();
  text.dataset.hebrew = words.map(([,surface,tail]) => surface+tail).join('');

  function renderRange(container,first,end,level) {
    if (level < levels.length) {
      const {kind,index} = levels[level];
      for (let j=first; j<end;) {
        const id = words[j][index];
        let next = j+1;
        while (next < end && words[next][index] === id) next++;
        if (id !== undefined) {
          const box = el('span',undefined,'structure-box '+kind+'-box');
          box.title = kind[0].toUpperCase()+kind.slice(1)+' '+id;
          box.dataset.unit = id;
          renderRange(box,j,next,level+1);
          container.append(box);
        } else renderRange(container,j,next,level+1);
        j = next;
      }
      return;
    }
    for (let j=first; j<end; j++) {
      const [id,surface,tail] = words[j];
      const highlighted = j >= start && j < start+n;
      const entry = data.lexicon[id];
      if (glosses && entry[2]) {
        const token = el('span',undefined,'glossed-word');
        const word = el(highlighted ? 'mark' : 'span',surface || '◌',surface ? '' : 'empty');
        word.title = entry.slice(0,3).join(' · ');
        const gloss = el('small',entry[2],'gloss');
        gloss.lang = 'en';
        gloss.dir = 'ltr';
        token.append(word,gloss);
        container.append(token);
      } else if (highlighted) {
        const word = el('mark',surface || '◌',surface ? '' : 'empty');
        word.title = entry.slice(0,3).join(' · ');
        container.append(word);
      } else container.append(surface);
      container.append(tail);
    }
  }
  renderRange(text,0,words.length,0);
}

function passage(i,reading,hits,n) {
  const card = el('article');
  const p = data.parts[i];
  const link = el('a',name(i)+' ↗');
  link.href = 'https://tonyjurg.github.io/Parashot/'+p.path+'/';
  let current = 0;
  function show(k) {
    current = k;
    const [v,start] = hits[k];
    const [ref,words] = reading[v];
    const text = el('p',undefined,'hebrew');
    text.dir = 'rtl';
    text.lang = 'he';
    renderVerse(text,words,start,n);
    card.replaceChildren(link,el('h3',data.books[p.book]+' '+ref));
    if (n) card.append(stepper(k,hits.length,'Hit',show));
    card.append(text);
  }
  card.addEventListener('annotationschange',() => show(current));
  show(0);
  return card;
}

async function evidence(request) {
  const {a,b,method} = state;
  const box = $('evidence');
  box.textContent = 'Loading Hebrew passages…';
  try {
    const [left,right] = await Promise.all([loadReading(a),loadReading(b)]);
    if (request !== version) return;
    const items = matches(a,b,left,right);
    if (!items.length) {
      box.textContent = 'No matches for this method. Try Jaccard or TF-IDF to explore shared vocabulary.';
      return;
    }
    if (method === 'jaccard') {
      const union = new Set([...left,...right].flatMap(([,words]) => words.map(w => w[0])));
      $('description').textContent = items.length+' shared lemmas ÷ '+union.size+' distinct lemmas in both readings combined. Each type counts equally.';
    }
    const label = el('label',method === 'crossref' ? 'Linked verses' : method === 'seq' ? 'Shared sequence' : 'Shared lemma');
    const select = el('select');
    select.id = 'hit';
    for (const [i,item] of items.entries()) select.add(new Option(item.label,i));
    label.append(select);
    const steps = el('div'), cards = el('div',undefined,'passages');
    const details = el('div');
    details.id = 'matchDetails';
    function show(i) {
      select.value = i;
      const {hits,n,entries} = items[i];
      if (n > 1) {
        const phrase = el('bdi',entries.map(e => e[1]).join(' '));
        phrase.dir = 'rtl';
        phrase.lang = 'he';
        details.replaceChildren(phrase, ' · '+entries.map(e => e[2]).join(' / '),
          el('br'),el('code',entries.map(e => e[0]).join(' ')));
      }
      steps.replaceChildren(stepper(i,items.length,'Match',show));
      cards.replaceChildren(passage(a,left,hits[0],n),passage(b,right,hits[1],n));
    }
    select.onchange = () => show(+select.value);
    box.replaceChildren(label,details,steps,cards);
    show(0);
    if (method !== 'crossref') {
      box.append(el('p','Highlighted examples show the same lemma or sequence. Browse each reading independently.','note'));
    }
  } catch (error) {
    if (request !== version) return;
    console.error(error);
    const retry = el('button','Retry');
    retry.onclick = () => evidence(++version);
    box.replaceChildren('Could not load the Hebrew text. ',retry);
  }
}

function download() {
  const names = data.parts.map(p => '"' + p.name.replaceAll('"','""') + '"');
  const rows = [[metric(),...names],...values.map((row,i) => [names[i],...row])];
  const csv = rows.map(row => row.join(',')).join('\r\n');
  const link = el('a');
  link.href = URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));
  link.download = 'parashot-' + metric() + '.csv';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),1000);
}

async function init() {
  data = await json('matrix');
  for (const id of ['a','b']) {
    data.parts.forEach((p,i) => $(id).add(new Option((i+1)+'. '+p.name,i)));
    $(id).onchange = () => {
      state[id] = +$(id).value;
      render();
    };
  }
  $('method').onchange = () => { state.method = $('method').value; render(); };
  $('length').onchange = () => { state.length = +$('length').value; render(); };
  $('swap').onclick = () => { [state.a,state.b] = [state.b,state.a]; render(); };
  $('more').onclick = () => { expanded = !expanded; ranking(); };
  $('annotations').onchange = () => {
    for (const card of document.querySelectorAll('#evidence article')) {
      card.dispatchEvent(new Event('annotationschange'));
    }
  };
  $('export').disabled = false;
  $('export').onclick = download;
  const standalone = location.protocol === 'file:';
  const copyLabel = standalone ? 'Copy results' : 'Copy link';
  $('copy').textContent = copyLabel;
  $('copy').onclick = async () => {
    const result = $('pair').textContent + ' · ' + $('method').selectedOptions[0].text
      + (state.method === 'seq' ? ' (' + state.length + ')' : '')
      + ' = ' + format(values[state.a][state.b]) + '\n'
      + ($('hit')?.selectedOptions[0]?.text || '') + '\n'
      + [...document.querySelectorAll('article')].map(card =>
        card.querySelector('h3').textContent + ' ' + card.querySelector('.hebrew').dataset.hebrew
      ).join('\n') + '\nBHSA 2021 · ETCBC · https://doi.org/10.17026/dans-z6y-skyh · CC BY-NC 4.0';
    const value = standalone ? result : location.href;
    try {
      await navigator.clipboard.writeText(value);
      $('copy').textContent = 'Copied';
      setTimeout(() => { $('copy').textContent = copyLabel; },1600);
    } catch { window.prompt(copyLabel,value); }
  };
  grid.onpointermove = event => {
    const hit = coords(event);
    const tip = $('tip');
    tip.hidden = !hit;
    if (!hit) return;
    const {a,b,x,y} = hit;
    tip.textContent = name(a)+' × '+name(b)+' · '+format(values[a][b]);
    tip.style.left = Math.max(0,Math.min(x+10,grid.clientWidth-tip.offsetWidth))+'px';
    tip.style.top = (y<60 ? y+16 : y-tip.offsetHeight-10)+'px';
  };
  grid.onpointerleave = () => { $('tip').hidden = true; };
  grid.onclick = event => {
    const hit = coords(event);
    if (hit) choose(hit.a,hit.b);
  };
  document.querySelector('.gradient').style.background = 'linear-gradient(to right,' +
    colors.map((c,i) => c+' '+i*12.5+'% '+(i+1)*12.5+'%').join(',')+')';
  $('status').hidden = true;
  $('app').hidden = false;
  restore();
  new ResizeObserver(draw).observe(grid);
  document.querySelector('a[href="#methods"]').onclick = event => {
    event.preventDefault();
    $('methods').open = true;
    $('methods').scrollIntoView();
  };
  window.addEventListener('hashchange',restore);
}

init().catch(error => {
  console.error(error);
  $('status').hidden = false;
  $('status').textContent = 'Could not load the matrix. Reload the page to try again.';
});
