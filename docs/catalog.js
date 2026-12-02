const tools = document.querySelector('#catalog-tools');
const search = document.querySelector('#search');
const domain = document.querySelector('#domain');
const count = document.querySelector('#catalog-count');
const empty = document.querySelector('#catalog-empty');
const groups = Array.from(document.querySelectorAll('.catalog-group'), element => ({
  element,
  cards: [...element.querySelectorAll('.catalog-card')],
}));
const total = groups.reduce((sum, group) => sum + group.cards.length, 0);

function updateCatalog() {
  const query = search.value.trim().toLowerCase();
  const filter = domain.value;
  let shown = 0;

  for (const { element, cards } of groups) {
    let groupCount = 0;
    for (const card of cards) {
      const matches = card.dataset.search.includes(query)
        && (filter === 'all' || filter === card.dataset.domain);
      card.hidden = !matches;
      if (matches) groupCount += 1;
    }
    element.hidden = groupCount === 0;
    shown += groupCount;
  }

  count.textContent = `${shown} / ${total} 道题`;
  empty.hidden = shown !== 0;
}

search.addEventListener('input', updateCatalog);
domain.addEventListener('change', updateCatalog);
updateCatalog();
tools.hidden = false;
document.documentElement.dataset.ready = 'true';
