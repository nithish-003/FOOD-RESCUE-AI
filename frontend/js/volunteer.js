(function () {
  let activePanel = "overview";
  let available = [], assigned = [], completed = [];

  function escapeHtml(value) {
    const div = document.createElement("div");
    div.textContent = value == null ? "" : String(value);
    return div.innerHTML;
  }
  function formatDate(value) { return value ? new Date(value).toLocaleString() : "Not recorded"; }
  function showAlert(message) { const el=document.querySelector("[data-alert]"); el.textContent=message; el.hidden=false; }

  async function loadAll() {
    const [overview, availableData, assignedData, completedData, profile] = await Promise.all([
      window.FoodRescueApi.get("/api/volunteers/overview",{authenticated:true}),
      window.FoodRescueApi.get("/api/volunteers/tasks/available",{authenticated:true}),
      window.FoodRescueApi.get("/api/volunteers/tasks/assigned",{authenticated:true}),
      window.FoodRescueApi.get("/api/volunteers/tasks/completed",{authenticated:true}),
      window.FoodRescueApi.get("/api/volunteers/profile",{authenticated:true})
    ]);
    document.querySelector("[data-volunteer-name]").textContent=overview.volunteer_name;
    document.querySelector("[data-stat-available]").textContent=overview.available_tasks;
    document.querySelector("[data-stat-assigned]").textContent=overview.assigned_tasks;
    document.querySelector("[data-stat-progress]").textContent=overview.in_progress_tasks;
    document.querySelector("[data-stat-completed]").textContent=overview.completed_tasks;
    available=availableData; assigned=assignedData; completed=completedData;
    document.querySelector("[data-profile]").innerHTML=
      "<h3>"+escapeHtml(profile.full_name)+"</h3>"+
      "<p><strong>Email:</strong> "+escapeHtml(profile.email)+"</p>"+
      "<p><strong>Phone:</strong> "+escapeHtml(profile.phone||"Not provided")+"</p>"+
      "<p><strong>Status:</strong> "+(profile.is_active?"Active":"Inactive")+"</p>";
    render();
  }

  function currentItems() {
    return activePanel==="available"?available:activePanel==="assigned"?assigned:activePanel==="completed"?completed:[];
  }

  function timeline(task) {
    const status=task.status;
    const steps=[
      ["Waiting for volunteer","waiting_for_volunteer",task.created_at],
      ["Volunteer assigned","assigned",task.assigned_at],
      ["Picked up from restaurant","picked_up",task.picked_up_at],
      ["Delivered to NGO","delivered",task.delivered_at],
      ["Delivery confirmed","confirmed",task.confirmed_at]
    ];
    const rank={waiting_for_volunteer:0,assigned:1,picked_up:2,delivered:3,confirmed:4};
    const current=rank[status]??0;
    return '<div class="progress-timeline">'+steps.map(function(step,index){
      return '<div class="timeline-step '+(index<=current?"done":"")+'"><span class="timeline-dot"></span><div><strong>'+escapeHtml(step[0])+'</strong><div>'+escapeHtml(formatDate(step[2]))+'</div></div></div>';
    }).join("")+'</div>';
  }

  function render() {
    const list=document.querySelector("[data-task-list]");
    list.hidden=["overview","profile"].includes(activePanel);
    if(list.hidden) return;
    const items=currentItems();
    list.innerHTML="";
    if(!items.length){ list.innerHTML='<article class="volunteer-card"><strong>No tasks found</strong><span>Check back after an NGO accepts a donation.</span></article>'; return; }
    items.forEach(function(task){
      const card=document.createElement("article"); card.className="task-card";
      card.innerHTML=
        "<h3>"+escapeHtml(task.food_name)+"</h3>"+
        '<p class="task-meta">'+escapeHtml(task.quantity+" "+task.unit)+" · "+escapeHtml(task.category.replace("_"," "))+'</p>'+
        '<p class="task-meta"><strong>Pickup:</strong> '+escapeHtml(task.pickup_address)+" · "+escapeHtml(task.restaurant_name)+'</p>'+
        '<p class="task-meta"><strong>Deliver to:</strong> '+escapeHtml(task.ngo_address)+" · "+escapeHtml(task.ngo_name)+'</p>'+
        '<p class="task-meta"><strong>Deadline:</strong> '+escapeHtml(formatDate(task.pickup_deadline))+'</p>'+
        timeline(task)+
        '<div class="task-actions">'+
        '<button class="btn btn-soft btn-sm" data-details="'+task.id+'">Details</button>'+
        (activePanel==="available"?'<button class="btn btn-forest btn-sm" data-accept="'+task.id+'">Accept</button><button class="btn btn-outline-danger btn-sm" data-decline="'+task.id+'">Decline</button>':
         activePanel==="assigned"?(task.status==="assigned"?'<button class="btn btn-forest btn-sm" data-pickup="'+task.id+'">Mark picked up</button>':task.status==="picked_up"?'<button class="btn btn-forest btn-sm" data-deliver="'+task.id+'">Mark delivered</button>':''):"")+
        "</div>";
      list.appendChild(card);
    });
  }

  async function action(path,method,body) {
    try { await window.FoodRescueApi[method](path,body||{}, {authenticated:true}); showAlert(method==="post"?"Task updated.":"Status updated."); await loadAll(); }
    catch(error){ showAlert(error.message); }
  }

  async function details(id) {
    try {
      const task=await window.FoodRescueApi.get("/api/volunteers/tasks/"+id,{authenticated:true});
      document.querySelector("[data-modal-body]").innerHTML=
        "<h2>"+escapeHtml(task.food_name)+"</h2>"+
        "<p>"+escapeHtml(task.description)+"</p>"+
        "<p><strong>Quantity:</strong> "+escapeHtml(task.quantity+" "+task.unit)+"</p>"+
        "<p><strong>Pickup address:</strong> "+escapeHtml(task.pickup_address)+"</p>"+
        "<p><strong>Restaurant:</strong> "+escapeHtml(task.restaurant_name)+" · "+escapeHtml(task.restaurant_contact)+"</p>"+
        "<p><strong>NGO address:</strong> "+escapeHtml(task.ngo_address)+"</p>"+
        "<p><strong>NGO contact:</strong> "+escapeHtml(task.ngo_name)+" · "+escapeHtml(task.ngo_contact)+"</p>"+
        "<p><strong>Pickup deadline:</strong> "+escapeHtml(formatDate(task.pickup_deadline))+"</p>"+timeline(task)+
        '<div class="mt-3"><button class="btn btn-soft" data-modal-close>Close</button></div>';
      document.querySelector("[data-modal]").hidden=false;
    } catch(error){ showAlert(error.message); }
  }

  document.querySelectorAll("[data-nav]").forEach(function(button){
    button.addEventListener("click",function(){
      activePanel=button.dataset.nav;
      document.querySelectorAll("[data-nav]").forEach(function(nav){nav.classList.toggle("is-active",nav===button);});
      document.querySelectorAll("[data-panel]").forEach(function(panel){panel.hidden=panel.dataset.panel!==activePanel;});
      render();
    });
  });
  document.querySelector("[data-task-list]").addEventListener("click",function(event){
    const accept=event.target.closest("[data-accept]");
    const decline=event.target.closest("[data-decline]");
    const pickup=event.target.closest("[data-pickup]");
    const deliver=event.target.closest("[data-deliver]");
    const detail=event.target.closest("[data-details]");
    if(accept) action("/api/volunteers/tasks/"+accept.dataset.accept+"/accept","post");
    if(decline) action("/api/volunteers/tasks/"+decline.dataset.decline+"/decline","post");
    if(pickup) action("/api/volunteers/tasks/"+pickup.dataset.pickup+"/status","patch",{status:"picked_up",confirmation:"Marked picked up from restaurant"});
    if(deliver) action("/api/volunteers/tasks/"+deliver.dataset.deliver+"/status","patch",{status:"delivered",confirmation:"Marked delivered to NGO"});
    if(detail) details(detail.dataset.details);
  });
  document.querySelector("[data-modal]").addEventListener("click",function(event){if(event.target===event.currentTarget||event.target.matches("[data-modal-close]")) event.currentTarget.hidden=true;});
  document.querySelectorAll("[data-refresh]").forEach(function(button){button.addEventListener("click",loadAll);});
  document.querySelectorAll("[data-logout]").forEach(function(button){button.addEventListener("click",function(){window.FoodRescueAuth.logout();window.location.replace("../login.html");});});

  (async function init(){
    try{
      const user=await window.FoodRescueAuth.me();
      if(user.role!=="volunteer"){window.location.replace("../login.html?reason=volunteer-required");return;}
      await loadAll();
      document.querySelector("[data-loading]").hidden=true;
      document.querySelector("[data-app]").hidden=false;
    }catch(error){window.location.replace("../login.html");}
  })();
})();
