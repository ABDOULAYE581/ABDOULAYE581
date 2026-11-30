(function(){
"use strict";
var NUM="77617957",PAYS="223";
function motionBehavior(){return window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"}
function $(i){return document.getElementById(i)}
function sys(){return document.querySelector('input[name="sys"]:checked').value}
function phone(){return window.CalySite ? window.CalySite.phone : "+"+PAYS+NUM}
function phoneLabel(){return phone().replace(/^(\+223)(\d{2})(\d{2})(\d{2})(\d{2})$/, "$1 $2 $3 $4 $5")}
function wa(m){return "https://wa.me/"+(window.CalySite ? window.CalySite.phone.replace(/\D/g,"") : PAYS+NUM)+"?text="+encodeURIComponent(m)}
function esc(s){return s.replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function norm(s){return s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g,"")}
var ICO=function(n){return '<svg class="ic" aria-hidden="true" focusable="false"><use href="#i-'+n+'"/></svg>'};

var T=[
{k:["batterie","charge","chargeur","autonomie","decharge"],t:"Batterie et charge",s:["Essayez un autre câble et un autre chargeur, sur une autre prise.","Nettoyez doucement le port de charge avec une brosse sèche, sans objet métallique, puis redémarrez le téléphone.",["Ouvrez Paramètres > Batterie et regardez quelles applications consomment le plus. Fermez ou désinstallez celles que vous n’utilisez pas.","Ouvrez Réglages > Batterie et regardez quelles apps consomment le plus. Fermez ou supprimez celles que vous n’utilisez pas."],"Activez le mode économie d’énergie et baissez la luminosité de l’écran."]},
{k:["allume","eteint","noir","bloque","fige","gele","freeze"],t:"Téléphone bloqué ou qui ne s’allume pas",s:["Branchez le téléphone au chargeur pendant au moins 15 minutes.",["Forcez le redémarrage : maintenez le bouton marche/arrêt appuyé 10 à 20 secondes.","Sur iPhone 8 ou plus récent : appuyez brièvement sur Volume +, puis Volume −, puis maintenez le bouton latéral jusqu’au logo Apple. Pour un modèle plus ancien, demandez la procédure adaptée à l’équipe."],"Si rien ne se passe, n’insistez pas : passez à l’assistance humaine."]},
{k:["lent","lenteur","ralenti","plante","bug","bugue","rame"],t:"Téléphone lent",s:["Redémarrez le téléphone.","Fermez les applications ouvertes en arrière-plan.","Mettez à jour le système et vos applications.","Libérez de l’espace en supprimant photos, vidéos et applications inutiles."]},
{k:["stockage","memoire","espace","plein"],t:"Stockage plein",s:[["Ouvrez Paramètres > Stockage pour voir ce qui prend de la place.","Ouvrez Réglages > Général > Stockage iPhone pour voir ce qui prend de la place."],"Avant de supprimer une photo, vérifiez que votre sauvegarde est accessible. Attention : une suppression peut se répercuter sur Google Photos ou iCloud si la synchronisation est active.","Supprimez les gros fichiers téléchargés et les applications que vous n’utilisez plus."]},
{k:["wifi","wi-fi","internet","connexion","reseau","donnees","4g","5g"],t:"Wi-Fi et internet",s:["Activez puis désactivez le mode avion.","Éteignez la box ou le routeur 30 secondes, puis rallumez-le.",["Ouvrez Paramètres > Wi-Fi, appuyez sur votre réseau, choisissez « Oublier », puis reconnectez-vous.","Ouvrez Réglages > Wi-Fi, appuyez sur l’icône « i » à côté du réseau, choisissez « Oublier ce réseau », puis reconnectez-vous."],"Vérifiez que votre forfait internet n’est pas épuisé."]},
{k:["whatsapp","message","messages","appel"],t:"WhatsApp",s:["Vérifiez que vous avez internet (ouvrez une page web pour tester).","Mettez WhatsApp à jour depuis le Play Store ou l’App Store.","Fermez WhatsApp complètement, puis redémarrez le téléphone.","Vérifiez l’espace de stockage libre. Attention : ne communiquez jamais le code à 6 chiffres reçu par SMS."]},
{k:["ecran","tactile","casse","fissure","touche"],t:"Écran",s:["Nettoyez l’écran avec un chiffon doux et retirez la protection ou la coque.","Redémarrez le téléphone.","Si l’écran est fissuré ou ne répond toujours pas, une réparation est probablement nécessaire : passez à l’assistance humaine."]},
{k:["chauffe","chaud","surchauffe"],t:"Téléphone qui chauffe",s:["Arrêtez de charger, retirez la coque et sortez du soleil.","Fermez les applications gourmandes (jeux, vidéo, GPS).","Éteignez le téléphone quelques minutes avant de le rallumer."]},
{k:["virus","pirat","hack","publicite","pub","suspect","mot de passe","scanner","securite"],t:"Sécurité et piratage",s:["Ne communiquez à personne votre mot de passe, code PIN ou code de validation.","Changez vos mots de passe (Google ou Apple, WhatsApp) depuis un appareil sûr.","Activez la vérification en deux étapes sur vos comptes.","Désinstallez les applications que vous ne reconnaissez pas, puis changez le mot de passe de votre Wi-Fi."]},
{k:["son","micro","haut-parleur","camera","photo"],t:"Son, micro ou caméra",s:["Vérifiez le volume et que le mode silencieux est désactivé.","Retirez la coque et nettoyez doucement les ouvertures.",["Ouvrez Paramètres > Applications > Autorisations et vérifiez l’accès au micro et à la caméra.","Ouvrez Réglages > Confidentialité et vérifiez l’accès au micro et à la caméra."],"Redémarrez le téléphone."]},
{k:["compte","comptes","facebook","tiktok","instagram","snapchat","gmail","pirate","reseaux sociaux"],t:"Comptes sociaux",s:["Changez votre mot de passe depuis un appareil sûr, avec un mot de passe long et unique.","Activez la vérification en deux étapes dans les paramètres de sécurité du compte.","Vérifiez les appareils connectés à votre compte et déconnectez ceux que vous ne reconnaissez pas.","Si vous n’avez plus accès au compte, utilisez « Mot de passe oublié » ou le centre d’aide de l’application. Ne donnez jamais le code reçu par SMS."]}
];
var F={t:"Diagnostic général",s:["Redémarrez le téléphone.","Mettez à jour le système et les applications concernées.","Vérifiez l’espace de stockage et la connexion internet.","Notez le message d’erreur exact s’il y en a un : il aidera notre équipe."]};

/* Pré-compilation : les mots courts (≤3 lettres) doivent correspondre au mot entier. */
T.forEach(function(o){o.r=o.k.map(function(w){
  var e=w.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");
  return new RegExp("(^|[^a-z0-9])"+e+(w.length<=3?"s?($|[^a-z0-9])":""));
})});
function pick(txt){
  var x=norm(txt),best=null,sc=0;
  T.forEach(function(o){var n=0;o.r.forEach(function(re){if(re.test(x))n++});if(n>sc){sc=n;best=o}});
  return best||F;
}

/* Adresse du serveur de l'assistant IA (fichier chat.php à placer à côté de cette page).
   Laissez "" pour utiliser uniquement le diagnostic guidé intégré. */
var AI_ENDPOINT="";
var cur=null,chat=[],mode="local",busy=false;
function st(s){return Array.isArray(s)?(cur.sys==="iPhone"?s[1]:s[0]):s}
function add(c,h){var d=document.createElement("div");d.className="m "+c;d.innerHTML=h;$("fil").appendChild(d);d.scrollIntoView({behavior:motionBehavior(),block:"nearest"})}
function progress(i,n){$("bar").style.width=Math.round(i/n*100)+"%";$("pl").textContent=i>=n?"Dernière étape":"Étape "+i+" sur "+n}
function show(){var s=$("diagnostic");s.style.display="block";$("dt").textContent=(mode==="ai"?"Assistant · ":"Diagnostic ")+cur.sys;s.scrollIntoView({behavior:motionBehavior(),block:"start"})}

function demarrer(){
  var v=$("pb").value.trim();
  if(v.length<3){$("er").style.display="block";$("pb").setAttribute("aria-invalid","true");$("pb").focus();return}
  $("er").style.display="none";$("pb").removeAttribute("aria-invalid");
  $("fil").innerHTML="";$("acts").innerHTML="";
  cur={v:v,sys:sys()};
  if(AI_ENDPOINT){startAI(v);return}
  startLocal(v,false);
}
function setMode(m){
  mode=m;var ai=m==="ai";
  document.querySelector(".prog").style.display=ai?"none":"";
  $("pl").style.display=ai?"none":"";
  $("cform").hidden=!ai;$("aihint").hidden=!ai;$("qr").hidden=true;
  $("dsub").textContent=ai?"Répondez aux questions de l’assistant, il vous guide pas à pas.":"Suivez le diagnostic, étape par étape.";
}
function startLocal(v,notice){
  setMode("local");$("fil").innerHTML="";$("acts").innerHTML="";
  cur.o=pick(v);cur.i=0;
  show();
  add("u",esc(v));
  if(!notice){var ao=autoReply(v);if(ao){showAuto(ao);return}}
  if(notice)add("a","L’assistant intelligent n’est pas disponible pour le moment. Voici un diagnostic guidé, étape par étape.");
  add("a","Merci. Je pense que votre problème concerne : <b>"+cur.o.t+"</b> ("+cur.sys+"). Suivons le diagnostic ensemble, étape par étape.");
  etape();
}
/* ---- Réponses automatiques instantanées (sans appel au serveur IA) ---- */
var AUTO=[
 {re:/(demande|demandent|envoie|envoient|donner|partager|communiquer).{0,40}(code|mot de passe|\bpin\b)|(code|mot de passe|\bpin\b).{0,40}(demande|envoy)/,a:"contact",
  t:"**Ne donnez jamais** votre code de validation, votre mot de passe ou votre code PIN à une autre personne, même si elle dit venir de WhatsApp, d’une banque ou d’un opérateur : c’est une arnaque courante.\nSi vous l’avez déjà donné, changez vos mots de passe, activez la vérification en deux étapes, puis contactez l’équipe.\nSi c’est l’application elle-même qui vous le demande, décrivez-moi ce qui se passe."},
 {re:/(install|poser|pose|mettre|monter).{0,30}(camera|videosurveillance|surveillance)|(camera|cameras|videosurveillance).{0,30}(install|pose|poser|devis|prix)/,a:"contact",
  t:"Oui, nous installons des **caméras de surveillance** : conseil sur le choix et l’emplacement, installation, enregistrement des vidéos et visionnage sur votre téléphone. Pour un devis, contactez l’équipe :"},
 {re:/\b(humain|conseiller|technicien)\b|(parler|joindre|contacter|appeler).{0,25}(quelqu|personne|equipe|vrai)/,a:"human"},
 {re:/(es[- ]?tu|etes[- ]?vous|tu es|vous etes).{0,15}(robot|\bia\b|humain|machine|\bbot\b)|\b(robot|chatbot)\b/,a:"contact",
  t:"Je suis l’assistant automatique de CALY IT MALI. Je peux vous guider pas à pas ; si besoin, une personne de l’équipe prend le relais :"},
 {re:/\b(prix|tarifs?|tarification|devis|cout|couter|coute|payant|gratuit|gratuite)\b/,a:"contact",
  t:"Les tarifs dépendent du service demandé et de votre situation : l’équipe vous donne un devis après avoir compris votre besoin. Contactez-la directement :"},
 {re:/\b(horaires?|ouvert|ouverts|ouverture|adresse|localisation)\b|ou (etes|se trouve)/,a:"contact",
  t:"Je n’ai pas les horaires ni l’adresse à vous donner ici. L’équipe vous répondra directement :"},
 {re:/(quels?|vos|que|liste).{0,25}services?|\bservices?\b.{0,15}(proposez|offrez|disponibles)|que (faites|proposez)[- ]vous/,a:"services",
  t:"Nous proposons quatre domaines : **assistance informatique** (téléphones, Wi-Fi, sécurité, données), **développement web** (sites, boutiques en ligne, applications), **maintenance** (appareils, sites, caméras de surveillance, suivi) et **réseaux sociaux** (récupération de comptes, boostage, monétisation, gestion)."},
 {re:/\b(merci|remercie|remercions|thanks|thank you|barka)\b/,a:"none",
  t:"Avec plaisir ! N’hésitez pas à revenir si besoin. Rappel : ne communiquez jamais votre mot de passe, code PIN ou code de validation."},
 {re:/(votre|vos|ton|tes) (numero|coordonnees|contact|whatsapp)|comment (vous )?(contacter|joindre)|\bcontact\b|vous (contacter|joindre)|numero de (telephone|l equipe)/,a:"contact",
  t:"Voici comment joindre l’équipe :"},
 {re:/^(bonjour|bonsoir|salut|coucou|hello|hi|salam|i ni ce|i ni sogoma|i ni tile|i ni su)\b/,max:5,a:"none",
  t:"Bonjour ! Je suis l’assistant de CALY IT MALI. Décrivez-moi votre problème (téléphone, Wi-Fi, sécurité, compte…) et je vous guide pas à pas."}
];
function autoReply(txt){
  var x=norm(txt).replace(/['’]/g," "),w=x.trim().split(/\s+/).length;
  for(var i=0;i<AUTO.length;i++){var o=AUTO[i];if(o.max&&w>o.max)continue;if(o.re.test(x))return o}
  return null;
}
function contactBtns(){
  var m="Bonjour CALY IT MALI, j’ai besoin d’aide pour mon téléphone ("+cur.sys+").";
  return '<a class="btn" href="tel:'+phone()+'">'+ICO("phone")+' Appeler le '+esc(phoneLabel())+'</a><a class="btn wa" target="_blank" rel="noopener" href="'+wa(m)+'">'+ICO("whatsapp")+' Écrire sur WhatsApp</a>';
}
function showAuto(o){
  if(o.a==="human"){humain();return}
  add("a",fmt(o.t));
  if(mode==="ai")chat.push({role:"assistant",content:o.t.replace(/\*\*/g,"")});
  var btns=o.a==="contact"?contactBtns():o.a==="services"?'<button class="btn" type="button" data-a="goserv">Voir nos services</button>':"";
  if(mode!=="ai")btns+='<button class="btn sec" type="button" data-a="new">Décrire mon problème</button>';
  $("acts").innerHTML=btns;
  if(mode==="ai")showQR();
}
function showQR(){$("qr").hidden=false}
function sendUser(v){
  v=v.trim();if(busy||!v)return;
  chat.push({role:"user",content:v.slice(0,1000)});add("u",esc(v));
  var o=autoReply(v);
  if(o){showAuto(o);return}
  ask();
}
/* ---- Assistant IA ---- */
function fmt(s){return esc(s).replace(/\*\*([^*\n]+)\*\*/g,"<b>$1</b>").replace(/\n/g,"<br>")}
function typing(on){
  var t=$("typing");
  if(on&&!t){t=document.createElement("div");t.id="typing";t.className="m a typing";t.setAttribute("aria-label","L’assistant écrit");t.innerHTML="<i></i><i></i><i></i>";$("fil").appendChild(t);t.scrollIntoView({behavior:motionBehavior(),block:"nearest"})}
  else if(!on&&t){t.remove()}
}
function lock(b){busy=b;if(b)$("qr").hidden=true;$("cin").disabled=b;$("cform").querySelector(".send").disabled=b}
function aiActions(){
  $("acts").innerHTML='<button class="btn" type="button" data-a="aiok">'+ICO("check")+' Problème résolu</button><button class="btn sec" type="button" data-a="aihelp">Parler à l’équipe</button>';
}
function startAI(v){
  setMode("ai");chat=[{role:"user",content:v}];
  $("fil").innerHTML="";$("acts").innerHTML="";
  show();add("u",esc(v));
  var o=autoReply(v);
  if(o)showAuto(o);else ask();
}
function ask(){
  lock(true);typing(true);$("acts").innerHTML="";
  var h=chat.slice(-12);while(h.length&&h[0].role!=="user")h.shift();
  var ctl=window.AbortController?new AbortController():null;
  var to=setTimeout(function(){if(ctl)ctl.abort()},30000);
  fetch(AI_ENDPOINT,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({device:cur.sys,messages:h}),signal:ctl?ctl.signal:undefined})
  .then(function(r){if(!r.ok)throw new Error("http "+r.status);return r.json()})
  .then(function(d){
    clearTimeout(to);typing(false);lock(false);
    if(!d||typeof d.reply!=="string"||!d.reply.trim())throw new Error("vide");
    chat.push({role:"assistant",content:d.reply});
    add("a",fmt(d.reply));aiActions();showQR();
    $("cin").focus({preventScroll:true});
  })
  .catch(function(){
    clearTimeout(to);typing(false);lock(false);
    if(chat.length<=1){startLocal(cur.v,true)}
    else{chat.pop();add("a","Je n’arrive pas à répondre pour le moment. Notre équipe peut vous aider directement.");humain()}
  });
}
function etape(){
  var o=cur.o,n=o.s.length,last=cur.i>=n-1;
  progress(cur.i+1,n);
  add("a","<b>Étape "+(cur.i+1)+" sur "+n+"</b><br>"+esc(st(o.s[cur.i])));
  $("acts").innerHTML=last
   ?'<button class="btn" type="button" data-a="ok">'+ICO("check")+' Problème résolu</button><button class="btn sec" type="button" data-a="ko">Toujours le problème</button>'
   :'<button class="btn" type="button" data-a="next">'+ICO("check")+' C’est fait, étape suivante</button><button class="btn sec" type="button" data-a="help">Je n’y arrive pas</button>';
}
function humain(){
  $("cform").hidden=true;$("aihint").hidden=true;$("qr").hidden=true;
  add("a","Pas de souci : ce problème demande peut-être une expertise supplémentaire. Notre équipe peut vous accompagner personnellement.");
  var m="Bonjour CALY IT MALI, j’ai un problème sur mon téléphone ("+cur.sys+") : "+cur.v;
  $("acts").innerHTML='<a class="btn" href="tel:'+phone()+'">'+ICO("phone")+' Appeler le '+esc(phoneLabel())+'</a><a class="btn wa" target="_blank" rel="noopener" href="'+wa(m)+'">'+ICO("whatsapp")+' Écrire sur WhatsApp</a><button class="btn sec" type="button" data-a="new">Nouveau problème</button>';
}
function fin(ok){
  if(ok){
    progress(1,1);
    add("a","Bravo, c’est réglé ! Revenez quand vous voulez. Rappel : ne communiquez jamais votre mot de passe, code PIN ou code de validation.");
    $("acts").innerHTML='<button class="btn" type="button" data-a="new">Nouveau problème</button>';
  } else humain();
}
function neuf(){
  $("diagnostic").style.display="none";$("pb").value="";chat=[];$("cform").hidden=true;$("aihint").hidden=true;$("qr").hidden=true;
  $("demarrer").scrollIntoView({behavior:motionBehavior()});
  setTimeout(function(){$("pb").focus({preventScroll:true})},400);
}
$("acts").addEventListener("click",function(e){
  var b=e.target.closest("button[data-a]");if(!b)return;
  var a=b.getAttribute("data-a");
  if(a==="next"){cur.i++;etape()}
  else if(a==="help")humain();
  else if(a==="ok")fin(1);
  else if(a==="ko")fin(0);
  else if(a==="aiok"){
    $("cform").hidden=true;$("aihint").hidden=true;$("qr").hidden=true;
    add("a","Bravo, c’est réglé ! Revenez quand vous voulez. Rappel : ne communiquez jamais votre mot de passe, code PIN ou code de validation.");
    $("acts").innerHTML='<button class="btn" type="button" data-a="new">Nouveau problème</button>';
  }
  else if(a==="goserv")$("services").scrollIntoView({behavior:motionBehavior()});
  else if(a==="aihelp")humain();
  else if(a==="new")neuf();
});
$("cform").addEventListener("submit",function(e){
  e.preventDefault();if(busy)return;
  var v=$("cin").value.trim();if(!v)return;
  $("cin").value="";$("cin").style.height="";
  sendUser(v);
});
$("qr").addEventListener("click",function(e){
  var b=e.target.closest("button[data-q]");if(b)sendUser(b.getAttribute("data-q"));
});
document.querySelector(".quick").addEventListener("click",function(e){
  var b=e.target.closest("button[data-p]");if(!b)return;
  $("pb").value=b.getAttribute("data-p");demarrer();
});
$("cin").addEventListener("keydown",function(e){
  if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();$("cform").dispatchEvent(new Event("submit",{cancelable:true}))}
});
$("cin").addEventListener("input",function(){this.style.height="auto";this.style.height=Math.min(this.scrollHeight,140)+"px"});
function waMain(){
  var v=$("pb").value.trim();
  window.open(wa("Bonjour CALY IT MALI, j’ai besoin d’un accompagnement pour mon téléphone ("+sys()+")."+(v?" Mon problème : "+v:"")),"_blank","noopener");
}
(function(){
  var tabs=Array.prototype.slice.call(document.querySelectorAll(".cat"));
  function sel(tab,focus){
    tabs.forEach(function(t){
      var on=t===tab;
      t.setAttribute("aria-selected",on?"true":"false");t.tabIndex=on?0:-1;
      $(t.getAttribute("aria-controls")).hidden=!on;
    });
    if(focus)tab.focus();
    if(window.innerWidth<720){var p=$(tab.getAttribute("aria-controls"));setTimeout(function(){p.scrollIntoView({behavior:motionBehavior(),block:"start"})},30)}
  }
  tabs.forEach(function(t,i){
    t.addEventListener("click",function(){sel(t,false)});
    t.addEventListener("keydown",function(e){
      var k=e.key,n=null;
      if(k==="ArrowRight"||k==="ArrowDown")n=tabs[(i+1)%tabs.length];
      else if(k==="ArrowLeft"||k==="ArrowUp")n=tabs[(i-1+tabs.length)%tabs.length];
      else if(k==="Home")n=tabs[0];else if(k==="End")n=tabs[tabs.length-1];
      if(n){e.preventDefault();sel(n,true)}
    });
  });
  var h=location.hash;
  var map={"#web":"t-web","#maintenance":"t-maint","#reseaux":"t-social"};
  if(map[h]){sel($(map[h]),false)}
})();
$("services").addEventListener("click",function(e){
  var b=e.target.closest("button[data-svc]");if(!b)return;
  window.open(wa("Bonjour CALY IT MALI, je souhaite en savoir plus sur votre service : "+b.getAttribute("data-svc")+"."),"_blank","noopener");
});
$("wa-main").addEventListener("click",waMain);
$("wa-bar").addEventListener("click",waMain);
$("form").addEventListener("submit",function(e){e.preventDefault();demarrer()});
$("pb").addEventListener("keydown",function(e){if((e.ctrlKey||e.metaKey)&&e.key==="Enter"){e.preventDefault();demarrer()}});
$("pb").addEventListener("input",function(){if($("pb").value.trim().length>=3)$("er").style.display="none"});

var PRE={
  Internet:"Problème de Wi-Fi ou de connexion internet : ",
  "Sécurité":"Problème de sécurité (virus, piratage, mot de passe) : ",
  Comptes:"Problème avec mon compte (Facebook, TikTok, WhatsApp…) : "
};
document.querySelector(".rub").addEventListener("click",function(e){
  var b=e.target.closest("[data-rub]");if(!b)return;
  var t=b.getAttribute("data-rub");
  if(t==="Assistance"){$("aide").scrollIntoView({behavior:motionBehavior()});return}
  if(t==="Android")$("s-and").checked=true;
  if(t==="iPhone")$("s-ios").checked=true;
  if(PRE[t])$("pb").value=PRE[t];
  $("demarrer").scrollIntoView({behavior:motionBehavior()});
  setTimeout(function(){var p=$("pb");p.focus({preventScroll:true});p.setSelectionRange(p.value.length,p.value.length)},450);
});
})();
