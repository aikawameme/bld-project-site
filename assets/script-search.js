/* 話数選択: キーワード・人数・タグで絞り込み */
(function(){
  var q=document.getElementById('ep-q');
  var people=document.getElementById('ep-people');
  var count=document.getElementById('ep-count');
  var empty=document.getElementById('ep-empty');
  var cards=[].slice.call(document.querySelectorAll('.episode-card'));
  var selected={};
  function inRange(n,range){
    if(!range)return true;
    var parts=range.split('-');
    var lo=parseInt(parts[0],10), hi=parts[1]?parseInt(parts[1],10):Infinity;
    return n>=lo&&n<=hi;
  }
  function apply(){
    var query=(q.value||'').trim().toLowerCase();
    var tags=Object.keys(selected).filter(function(t){return selected[t];});
    var shown=0;
    cards.forEach(function(card){
      var cardTags=(card.getAttribute('data-tags')||'').split('|');
      var ok=(!query||(card.getAttribute('data-search')||'').toLowerCase().indexOf(query)>=0)
        &&inRange(parseInt(card.getAttribute('data-people'),10),people.value)
        &&tags.every(function(t){return cardTags.indexOf(t)>=0;});
      card.hidden=!ok;
      if(ok)shown++;
    });
    count.textContent=shown+' / '+cards.length+'話';
    empty.style.display=shown?'none':'block';
  }
  q.addEventListener('input',apply);
  people.addEventListener('change',apply);
  document.querySelectorAll('[data-tag-filter]').forEach(function(btn){
    btn.addEventListener('click',function(){
      var tag=btn.getAttribute('data-tag-filter');
      selected[tag]=!selected[tag];
      btn.classList.toggle('active',!!selected[tag]);
      btn.setAttribute('aria-pressed',selected[tag]?'true':'false');
      apply();
    });
  });
  var param=new URLSearchParams(location.search).get('tag');
  if(param){
    document.querySelectorAll('[data-tag-filter]').forEach(function(btn){
      if(btn.getAttribute('data-tag-filter')===param)btn.click();
    });
  }
  apply();
})();
