/* キャラクター一覧: チームタブ・検索・ソート・表示切替 */
/* filter + search */
var activeFilter='all', query='';
function apply(){
  var visible=0;
  document.querySelectorAll('.team-block').forEach(function(block){
    var teamOk = activeFilter==='all'||block.getAttribute('data-team')===activeFilter;
    var any=false;
    block.querySelectorAll('.card').forEach(function(card){
      var ok=teamOk&&(!query||card.getAttribute('data-search').indexOf(query)>-1);
      card.style.display=ok?'':'none';
      if(ok){any=true;visible++;}
    });
    block.style.display=any?'':'none';
  });
  document.getElementById('empty').style.display=visible?'none':'block';
  document.getElementById('count').textContent=visible+'名を表示中';
}
document.querySelectorAll('.filter').forEach(function(btn){
  btn.addEventListener('click',function(){
    document.querySelectorAll('.filter').forEach(function(b){b.classList.remove('active');b.setAttribute('aria-selected','false');});
    btn.classList.add('active'); btn.setAttribute('aria-selected','true');
    activeFilter=btn.getAttribute('data-filter');
    apply();
  });
});
document.getElementById('q').addEventListener('input',function(e){
  query=e.target.value.trim().toLowerCase(); apply();
});

/* sort + view */
function sortCards(mode){
  document.querySelectorAll('.team-block .grid').forEach(function(grid){
    var cards=Array.prototype.slice.call(grid.querySelectorAll('.card'));
    cards.sort(function(a,b){
      var av,bv;
      if(mode==='age-asc'||mode==='age-desc'){av=+a.getAttribute('data-age')||0;bv=+b.getAttribute('data-age')||0;return mode==='age-asc'?av-bv:bv-av;}
      if(mode==='height-asc'||mode==='height-desc'){av=+a.getAttribute('data-height')||0;bv=+b.getAttribute('data-height')||0;return mode==='height-asc'?av-bv:bv-av;}
      if(mode==='name'){return a.getAttribute('data-name').localeCompare(b.getAttribute('data-name'));}
      return (+a.getAttribute('data-open'))-(+b.getAttribute('data-open'));
    });
    cards.forEach(function(card){grid.appendChild(card);});
  });
}
document.getElementById('sort').addEventListener('change',function(e){sortCards(e.target.value);});
document.querySelectorAll('[data-view]').forEach(function(btn){
  btn.addEventListener('click',function(){
    document.querySelectorAll('[data-view]').forEach(function(b){
      var on=b===btn; b.classList.toggle('active',on); b.setAttribute('aria-pressed',on?'true':'false');
    });
    document.querySelectorAll('.team-block .grid').forEach(function(grid){
      grid.classList.toggle('list',btn.getAttribute('data-view')==='list');
    });
  });
});

/* URLハッシュでチームタブを初期選択（例: characters.html#lads） */
(function(){
  var h=(location.hash||'').replace('#','');
  if(!h)return;
  var btn=document.querySelector('.filter[data-filter="'+h+'"]');
  if(btn)btn.click();
})();
