// Filters the archive list. The list itself is plain HTML, so it still works without this file.
{
  const box = document.getElementById('q');
  const count = document.getElementById('count');
  const text = window.RADAR_INDEX || {};
  const items = [...document.querySelectorAll('.month li')];
  const plain = s => s.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '');
  const hay = new Map(items.map(li => [li, plain((text[li.dataset.day] || '') + ' ' + li.textContent)]));

  function filter() {
    const words = plain(box.value).split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const li of items) {
      const hit = words.every(w => hay.get(li).includes(w));
      li.hidden = !hit;
      if (hit) shown++;
    }
    for (const m of document.querySelectorAll('.month')) m.hidden = !m.querySelector('li:not([hidden])');
    count.textContent = !words.length ? count.dataset.all
      : shown ? count.dataset.match.replace('{shown}', shown).replace('{all}', items.length)
      : count.dataset.none;
  }
  if (box) {
    box.closest('form').hidden = false;
    box.closest('form').addEventListener('submit', e => e.preventDefault());
    box.addEventListener('input', filter);
    filter();
  }
}
