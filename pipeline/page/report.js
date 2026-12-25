/* "Report a mistake" links (a.report) open an email to the site's maintainer. It names the page, with its
   filters, and the request when the link is in a request's letter panel (data-about). */
(function(){
  var to=["mzoorob","gmail.com"].join("@");
  function set(a){
    var about=a.getAttribute("data-about");
    a.href="mailto:"+to+"?subject="+encodeURIComponent("Mistake on the community board budget requests site")+
      "&body="+encodeURIComponent("What is wrong:\n\n\n\n"+(about?"Request: "+about+"\n":"")+"Page: "+location.href);
    a.title="Email "+to;
  }
  // The address changes as filters do, so each link is written again when it is used.
  ["mouseover","focusin","click"].forEach(function(ev){ document.addEventListener(ev,function(e){
    var a=e.target.closest&&e.target.closest("a.report"); if(a) set(a); },true); });
  [].forEach.call(document.querySelectorAll("a.report"),set);
})();
