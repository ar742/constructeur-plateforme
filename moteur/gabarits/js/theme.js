/* theme.js — bascule clair / sombre. Sans choix mémorisé, la page suit le réglage du système.
   La ligne qui pose « data-theme » avant le premier affichage est dans chaque page (moteur/lib/rendu.py). */
(function(){
  function actuel(){var a=document.documentElement.getAttribute('data-theme');
    return a||(window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');}
  function peindre(){var b=document.getElementById('themeBtn');if(!b)return;var d=actuel()==='dark';
    b.textContent=d?'☀':'☾';b.title=d?'Passer au thème clair':'Passer au thème sombre';b.setAttribute('aria-label',b.title);}
  window.basculerTheme=function(){var n=actuel()==='dark'?'light':'dark';
    document.documentElement.setAttribute('data-theme',n);try{localStorage.setItem('theme',n);}catch(e){}peindre();};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',peindre);else peindre();
})();
