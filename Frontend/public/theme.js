(function () {
  var saved = null
  try { saved = localStorage.getItem('sahayak.theme') } catch { /* storage may be blocked */ }
  var dark = saved ? saved === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
})()
