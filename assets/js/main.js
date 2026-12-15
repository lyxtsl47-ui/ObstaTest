const el = id => document.getElementById(id);
const clips = [...document.querySelectorAll('.clip')];
const player = el('player');
const number = i => String(i + 1).padStart(2, '0');
let active = 0;
let speed = 1;

function select(i, play) {
  const clip = clips[i];
  active = i;
  clips.forEach(c => c.setAttribute('aria-current', c === clip));
  const {title, tag, meta} = clip.dataset;
  if (i === 0) player.removeAttribute('poster');
  else player.poster = clip.querySelector('img').src;
  player.src = clip.href;
  player.defaultPlaybackRate = player.playbackRate = speed;
  el('count').textContent = number(i) + ' / 08';
  el('context').textContent = tag + ' · ' + meta;
  el('current').textContent = title;
  el('explanation').textContent = clip.querySelector('[hidden]').textContent;
  el('direct').href = clip.href;
  if (play) {
    history.replaceState(null, '', '#clip-' + number(i));
    player.play().catch(() => {});
  }
  el('screen').scrollIntoView({block:'start'});
}
clips.forEach((c,i) => c.onclick = e => {
  if (e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault();
  select(i,true);
  player.focus({preventScroll:true});
});
function step(delta) {
  let i = active;
  do { i = (i + delta + clips.length) % clips.length; } while (clips[i].hidden && i !== active);
  select(i,true);
}
el('previous').onclick = () => step(-1);
el('next').onclick = () => step(1);
el('loop').onclick = e => {
  player.loop = !player.loop;
  e.currentTarget.setAttribute('aria-pressed',player.loop);
};
el('speed').onclick = () => {
  player.playbackRate = speed === 1 ? 0.5 : speed === 0.5 ? 0.25 : 1;
};
player.onratechange = () => {
  speed = player.playbackRate;
  el('speed').textContent = speed + '×';
  el('speed').setAttribute('aria-label','Playback speed ' + speed + 'x');
};
const filters = document.querySelectorAll('[data-filter]');
filters.forEach(btn => btn.onclick = () => {
  filters.forEach(b => b.setAttribute('aria-pressed', b === btn));
  const key = btn.dataset.filter;
  clips.forEach(c => c.hidden = key !== 'all' && !c.dataset.group.split(' ').includes(key));
});
function deepLink() {
  const match = location.hash.match(/^#clip-0([1-8])$/);
  if (match) {
    el('demos').querySelector('[data-filter="all"]').click();
    select(Number(match[1])-1,false);
  }
}
window.addEventListener('hashchange',deepLink);
deepLink();

const box = el('lightbox');
document.querySelectorAll('.zoomable').forEach(img => {
  img.tabIndex = 0;
  img.onclick = () => {
    el('lightbox-img').src = img.src;
    el('lightbox-img').alt = img.alt;
    box.classList.add('open');
  };
  img.onkeydown = e => { if (e.key === 'Enter') img.click(); };
});
box.onclick = () => box.classList.remove('open');
document.addEventListener('keydown', e => { if (e.key === 'Escape') box.click(); });
