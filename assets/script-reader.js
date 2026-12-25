/* voice drama script */
(function(){
  var reader=document.getElementById('script-reader');
  document.querySelectorAll('[data-script-tab]').forEach(function(tab){
    tab.addEventListener('click',function(){
      document.querySelectorAll('[data-script-tab]').forEach(function(t){
        t.classList.toggle('active',t===tab);
        t.setAttribute('aria-selected',t===tab?'true':'false');
      });
      document.querySelectorAll('[data-script-panel]').forEach(function(panel){
        panel.hidden=panel.getAttribute('data-script-panel')!==tab.getAttribute('data-script-tab');
      });
    });
  });
  if(!reader)return;
  document.querySelectorAll('[data-script-size]').forEach(function(btn){
    btn.addEventListener('click',function(){
      document.querySelectorAll('[data-script-size]').forEach(function(b){
        b.classList.toggle('active',b===btn);
      });
      reader.setAttribute('data-size',btn.getAttribute('data-script-size'));
    });
  });
  var toggle=document.getElementById('script-directions');
  if(toggle)toggle.addEventListener('change',function(){
    reader.classList.toggle('hide-directions',!toggle.checked);
  });
})();
