document.querySelectorAll('.tab').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'))
    document.querySelectorAll('.tab-content').forEach(c => c.classList.add('hidden'))
    btn.classList.add('active')
    const panel = document.getElementById('tab-' + btn.dataset.tab)
    if (panel) panel.classList.remove('hidden')
  })
})
