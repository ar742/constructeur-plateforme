/* qcm.js — QCM d'entraînement : domaine, groupe, lot ; plusieurs bonnes réponses possibles ; notes partielles. Données : donnees/qcm.js. */
(function(){
  var p=C.params(),E=C.esc,D=window.QCM||[],d=0,g=+p.g||0,l=+p.l||0,rep={},valide=false;
  D.forEach(function(x,i){if(x.d===p.d)d=i;});
  function id(x){return document.getElementById(x);}
  function txt(s){return E(s).replace(/&lt;(\/?)(b|i|em|sub|sup|code|br)&gt;/g,'<$1$2>');}
  function lot(){var G=D[d].g;if(!G[g])g=0;if(!G[g].lots[l])l=0;return G[g].lots[l];}
  function cle(){return 'qcm:'+[D[d].d,g,l].join(':');}
  function charger(){rep={};valide=false;try{var o=JSON.parse(sessionStorage.getItem(cle())||'null');if(o){rep=o.r||{};valide=!!o.v;}}catch(e){}}
  function garder(){try{sessionStorage.setItem(cle(),JSON.stringify({r:rep,v:valide}));}catch(e){}}
  function note(q,r){var b=0,m=0;(r||[]).forEach(function(i){if(q.v.indexOf(i)>=0)b++;else m++;});return Math.max(0,(b-m)/q.v.length);}
  function nb(x){return String(Math.round(x*100)/100).replace('.',',');}
  function bts(el,L,i,cls,f){el.innerHTML=L.length<2&&cls!=='lot'?'':L.map(function(t,j){return '<button type="button" class="'+cls+'" aria-pressed="'+(j===i)+'">'+E(t)+'</button>';}).join('');
    [].forEach.call(el.children,function(b,j){b.onclick=function(){f(j);charger();adresse();rendre();};});}
  function adresse(){C.url({d:D[d].d,g:g,l:l},true);}
  function rendre(){
    var L=lot(),G=D[d].g;
    bts(id('qD'),D.map(function(x){return x.nom;}),d,'dom',function(j){d=j;g=l=0;});
    bts(id('qG'),G.map(function(x){return x.g;}),g,'',function(j){g=j;l=0;});
    bts(id('qL'),G[g].lots.map(function(x,j){return 'Lot '+(j+1);}),l,'lot',function(j){l=j;});
    var fait=L.q.filter(function(q,i){return (rep[i]||[]).length;}).length,tot=0;
    id('qSt').textContent=(L.t?L.t+' — ':'')+L.q.length+' questions ; une ou plusieurs bonnes réponses. '+(valide?'':fait+' / '+L.q.length+' répondues.');
    id('qGr').innerHTML=L.q.map(function(q,i){var r=rep[i]||[],n=note(q,r);tot+=n;
      return '<div class="q-c'+(valide?(n===1?' ok':n>0?' part':' ko'):'')+'"><div class="q-t"><span class="q-n">'+(i+1)+'</span>'+txt(q.t)+'</div><div class="q-r">'+
        q.r.map(function(x,j){var on=r.indexOf(j)>=0;return '<button type="button" data-q="'+i+'" data-r="'+j+'" aria-pressed="'+on+'"'+(valide?' disabled class="'+(q.v.indexOf(j)>=0?'juste':on?'faux':'')+'"':'')+'><b>'+'ABCDEF'.charAt(j)+'</b>'+txt(x)+'</button>';}).join('')+'</div>'+
        (valide?'<div class="q-cor"><b>'+(n===1?'Juste':nb(n)+' point')+'</b> — '+txt(q.c)+(q.l.length?' <span class="es-n">'+q.l.map(function(x){return '<a href="'+E(x[1])+'">'+E(x[0])+'</a>';}).join(' · ')+'</span>':'')+'</div>':'')+'</div>';}).join('');
    var b=id('qBil');b.hidden=!valide;if(valide)b.innerHTML='<b>Note : '+nb(tot)+' / '+L.q.length+'</b>, soit '+Math.round(100*tot/L.q.length)+' %. Les cases vertes sont les bonnes réponses ; chaque question renvoie au programme ou à une épreuve.';
    id('qVal').textContent=valide?'Corrigé':'Valider';id('qVal').disabled=valide||!fait;}
  id('qGr').addEventListener('click',function(ev){var b=ev.target.closest('button[data-q]');if(!b||valide)return;var i=+b.getAttribute('data-q'),j=+b.getAttribute('data-r'),r=rep[i]=rep[i]||[],k=r.indexOf(j);
    if(k>=0)r.splice(k,1);else r.push(j);garder();rendre();});
  id('qVal').onclick=function(){valide=true;garder();rendre();window.scrollTo(0,0);};
  id('qRaz').onclick=function(){rep={};valide=false;garder();rendre();};
  charger();rendre();document.documentElement.classList.add('pret');
})();
