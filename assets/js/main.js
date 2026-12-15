const cases = [...document.querySelectorAll('article')];
const filters = [...document.querySelectorAll('[data-filter]')];
const videos = cases.map(item => item.querySelector('video'));

function filter(key) {
  filters.forEach(btn => btn.setAttribute('aria-pressed', btn.dataset.filter === key));
  cases.forEach((item,i) => {
    item.hidden = key !== 'all' && key !== item.dataset.group;
    if (item.hidden) videos[i].pause();
  });
}
filters.forEach(btn => btn.onclick = () => filter(btn.dataset.filter));
cases.forEach((item,i) => {
  const player = videos[i];
  const speed = item.querySelector('.speed');
  const loop = item.querySelector('.loop');
  player.onplay = () => videos.forEach(other => {
    if (player !== other) other.pause();
  });
  speed.onclick = () => {
    const rate = player.playbackRate;
    player.playbackRate = rate === 1 ? 0.5 : rate === 0.5 ? 0.25 : 1;
  };
  player.onratechange = () => speed.textContent = player.playbackRate + '×';
  loop.onclick = () => {
    player.loop = !player.loop;
    loop.setAttribute('aria-pressed',player.loop);
  };
});
function reveal() {
  const selected = cases.find(item => '#' + item.id === location.hash);
  if (selected) {
    if (selected.hidden) filter('all');
    selected.scrollIntoView();
  }
}
window.addEventListener('hashchange',reveal);
document.querySelector('.lead .action').onclick = () => filter('all');
const modal = document.querySelector('dialog');
const large = modal.querySelector('img');
document.querySelectorAll('.zoom').forEach(link => link.onclick = e => {
  if (e.ctrlKey || e.metaKey || !modal.showModal) return;
  e.preventDefault();
  large.src = link.href;
  large.alt = link.querySelector('img').alt;
  modal.showModal();
});
modal.onclick = () => modal.close();
