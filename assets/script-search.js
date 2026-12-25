/* 話数選択: メイン/サブのタブ + キーワード・人数・タグで絞り込み */
(function(){
  var q=document.getElementById('ep-q');
  var people=document.getElementById('ep-people');
  var count=document.getElementById('ep-count');
  var empty=document.getElementById('ep-empty');
  var cards=[].slice.call(document.querySelectorAll('.episode-card'));
  var tabs=[].slice.call(document.querySelectorAll('[data-story-tab]'));
  var descs=[].slice.call(document.querySelectorAll('[data-story-desc]'));
  var selected={};
  var story=null;
  tabs.forEach(function(tab){
    if(tab.classList.contains('active'))story=tab.getAttribute('data-story-tab');
  });
  function inRange(n,range){
    if(!range)return true;
    var parts=range.split('-');
    var lo=parseInt(parts[0],10), hi=parts[1]?parseInt(parts[1],10):Infinity;
    return n>=lo&&n<=hi;
  }
  function apply(){
    var query=(q.value||'').trim().toLowerCase();
    var tags=Object.keys(selected).filter(function(t){return selected[t];});
    var shown=0,total=0;
    cards.forEach(function(card){
      var inTab=story===null||story===''||card.getAttribute('data-story')===story;
      if(inTab)total++;
      var cardTags=(card.getAttribute('data-tags')||'').split('|');
      var ok=inTab
        &&(!query||(card.getAttribute('data-search')||'').toLowerCase().indexOf(query)>=0)
        &&inRange(parseInt(card.getAttribute('data-people'),10),people.value)
        &&tags.every(function(t){return cardTags.indexOf(t)>=0;});
      card.hidden=!ok;
      if(ok)shown++;
    });
    count.textContent=shown+' / '+total+'話';
    empty.style.display=shown?'none':'block';
    empty.textContent=total===0
      ?'このタブの台本はまだ公開されていません。'
      :'条件に合う台本がありません。検索条件を変えてみてください。';
  }
  function selectTab(value){
    story=value;
    tabs.forEach(function(tab){
      var on=tab.getAttribute('data-story-tab')===value;
      tab.classList.toggle('active',on);
      tab.setAttribute('aria-pressed',on?'true':'false');
    });
    descs.forEach(function(desc){
      desc.hidden=desc.getAttribute('data-story-desc')!==value;
    });
    apply();
  }
  tabs.forEach(function(tab){
    tab.addEventListener('click',function(){selectTab(tab.getAttribute('data-story-tab'));});
  });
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
  var params=new URLSearchParams(location.search);
  if(params.get('story')!==null)selectTab(params.get('story'));
  if(params.get('tag')){
    document.querySelectorAll('[data-tag-filter]').forEach(function(btn){
      if(btn.getAttribute('data-tag-filter')===params.get('tag'))btn.click();
    });
  }
  apply();
})();
