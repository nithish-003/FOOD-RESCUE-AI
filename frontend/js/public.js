(function () {
  function escapeHtml(value) {
    const node=document.createElement("div");
    node.textContent=value==null?"":String(value);
    return node.innerHTML;
  }
  function formatDate(value) {
    return value ? new Date(value).toLocaleString() : "Not specified";
  }
  async function loadImpact() {
    const impact=await window.FoodRescueApi.get("/api/public/impact");
    document.querySelector("[data-impact-completed]").textContent=impact.completed_donations;
    document.querySelector("[data-impact-ngos]").textContent=impact.ngos_helped;
    document.querySelector("[data-impact-volunteers]").textContent=impact.active_volunteers;
    document.querySelector("[data-impact-quantity]").textContent=impact.food_rescued_quantity;
    document.querySelector("[data-impact-meals]").textContent=impact.estimated_meals_served;
    document.querySelector("[data-meals-formula]").textContent="*"+impact.meals_estimate_formula;
  }
  async function loadDonations() {
    const location=document.querySelector("[data-donation-search]").value.trim();
    const category=document.querySelector("[data-category]").value;
    const params=new URLSearchParams({page:"1",page_size:"12"});
    if(location) params.set("location",location);
    if(category) params.set("category",category);
    const page=await window.FoodRescueApi.get("/api/public/donations?"+params.toString());
    const grid=document.querySelector("[data-donations]");
    grid.innerHTML="";
    if(!page.items.length){grid.innerHTML='<article class="public-card"><h3>No available donations</h3><p class="public-meta">Check back for newly published food.</p></article>';return;}
    page.items.forEach(function(item){
      const card=document.createElement("article");card.className="public-card";
      card.innerHTML="<h3>"+escapeHtml(item.food_name)+"</h3>"+
        '<p class="public-meta">'+escapeHtml(item.category.replace("_"," "))+" · "+escapeHtml(item.quantity+" "+item.unit)+'</p>'+
        "<p>"+escapeHtml(item.description)+"</p>"+
        '<p class="public-meta"><i class="bi bi-clock"></i> Pickup deadline: '+escapeHtml(formatDate(item.pickup_deadline))+"</p>";
      grid.appendChild(card);
    });
  }
  async function loadNgos() {
    const page=await window.FoodRescueApi.get("/api/public/ngos?page=1&page_size=24");
    const grid=document.querySelector("[data-ngos]");
    grid.innerHTML="";
    if(!page.items.length){grid.innerHTML='<article class="public-card"><h3>No NGOs listed</h3></article>';return;}
    page.items.forEach(function(item){
      const card=document.createElement("article");card.className="public-card";
      card.innerHTML="<h3>"+escapeHtml(item.name)+(item.is_verified?' <i class="bi bi-patch-check-fill text-success"></i>':"")+"</h3>"+
        "<p>"+escapeHtml(item.description)+"</p>"+
        '<p class="public-meta">'+escapeHtml(item.city+", "+item.state)+' · '+(item.is_available?"Available":"Currently unavailable")+"</p>";
      grid.appendChild(card);
    });
  }
  document.querySelector("[data-donation-refresh]").addEventListener("click",loadDonations);
  Promise.all([loadImpact(),loadDonations(),loadNgos()]).catch(function(error){
    document.querySelector("[data-donations]").textContent=error.message;
  });
})();
