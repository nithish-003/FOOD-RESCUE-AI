(function () {
  let userPage=1, donationPage=1, ngoPage=1, activePanel="overview";
  function escapeHtml(value){const n=document.createElement("div");n.textContent=value==null?"":String(value);return n.innerHTML;}
  function showAlert(message){const el=document.querySelector("[data-alert]");el.textContent=message;el.hidden=false;}
  function formatDate(value){return value?new Date(value).toLocaleString(): "—";}

  async function loadOverview(){
    const [overview,activity]=await Promise.all([
      window.FoodRescueApi.get("/api/admin/overview",{authenticated:true}),
      window.FoodRescueApi.get("/api/admin/activity?limit=20",{authenticated:true})
    ]);
    document.querySelector("[data-stat-users]").textContent=overview.total_users;
    document.querySelector("[data-stat-donations]").textContent=overview.total_donations;
    document.querySelector("[data-stat-ngos]").textContent=overview.active_ngos;
    document.querySelector("[data-stat-volunteers]").textContent=overview.active_volunteers;
    const body=document.querySelector("[data-activity]");
    body.innerHTML="";
    activity.forEach(function(item){
      const row=document.createElement("tr");
      row.innerHTML="<td>"+escapeHtml(formatDate(item.created_at))+"</td><td>"+escapeHtml(item.activity_type)+"</td><td>"+escapeHtml(item.description)+"</td>";
      body.appendChild(row);
    });
  }
  async function loadUsers(){
    const params=new URLSearchParams({page:String(userPage),page_size:"20"});
    const search=document.querySelector("[data-user-search]").value.trim();
    const role=document.querySelector("[data-user-role]").value;
    if(search) params.set("search",search);if(role)params.set("role",role);
    const page=await window.FoodRescueApi.get("/api/admin/users?"+params.toString(),{authenticated:true});
    const body=document.querySelector("[data-users-table]");
    body.innerHTML="";
    page.items.forEach(function(user){
      const row=document.createElement("tr");
      row.innerHTML="<td>"+escapeHtml(user.full_name)+"</td><td>"+escapeHtml(user.email)+"</td><td>"+escapeHtml(user.role)+"</td><td>"+(user.is_active?"Active":"Inactive")+"</td>"+
        '<td><button class="btn btn-sm '+(user.is_active?"btn-outline-danger":"btn-forest")+'" data-toggle-user="'+user.id+'" data-active="'+(!user.is_active)+'">'+(user.is_active?"Deactivate":"Activate")+"</button>"+
        (user.role==="ngo"||user.role==="volunteer"?'<button class="btn btn-sm btn-soft ms-1" data-verify-user="'+user.id+'" data-verified="'+(!user.is_verified)+'">'+(user.is_verified?"Unverify":"Verify")+"</button>":"")+"</td>";
      body.appendChild(row);
    });
  }
  async function loadDonations(){
    const params=new URLSearchParams({page:String(donationPage),page_size:"20"});
    const search=document.querySelector("[data-donation-search]").value.trim();
    const status=document.querySelector("[data-donation-status]").value;
    if(search)params.set("search",search);if(status)params.set("status",status);
    const page=await window.FoodRescueApi.get("/api/admin/donations?"+params.toString(),{authenticated:true});
    const body=document.querySelector("[data-donations-table]");
    body.innerHTML="";
    page.items.forEach(function(donation){
      const row=document.createElement("tr");
      row.innerHTML="<td>"+escapeHtml(donation.reference)+"</td><td>"+escapeHtml(donation.food_name)+"</td><td>"+escapeHtml(donation.status)+"</td><td>"+escapeHtml(formatDate(donation.pickup_deadline))+"</td>"+
        '<td><button class="btn btn-sm btn-outline-danger" data-moderate-donation="'+donation.id+'">Cancel</button></td>';
      body.appendChild(row);
    });
  }
  async function loadOrganizations(){
    const location=document.querySelector("[data-ngo-location]").value.trim();
    const params=new URLSearchParams({page:String(ngoPage),page_size:"100"});
    if(location) params.set("location",location);
    const page=await window.FoodRescueApi.get("/api/public/ngos?"+params.toString());
    const body=document.querySelector("[data-organizations-table]");
    body.innerHTML="";
    page.items.forEach(function(ngo){
      const row=document.createElement("tr");
      row.innerHTML="<td>"+escapeHtml(ngo.name)+"</td><td>"+escapeHtml(ngo.city+", "+ngo.state)+"</td><td>"+(ngo.is_verified?"Verified":"Pending")+"</td><td>"+(ngo.is_available?"Available":"Unavailable")+"</td>"+
        '<td><button class="btn btn-sm btn-soft" data-verify-ngo="'+ngo.id+'" data-verified="'+(!ngo.is_verified)+'">'+(ngo.is_verified?"Unverify":"Verify")+"</button></td>";
      body.appendChild(row);
    });
  }
  async function loadReport(){
    const days=document.querySelector("[data-report-days]").value;
    const report=await window.FoodRescueApi.get("/api/admin/reports?period_days="+days,{authenticated:true});
    const grid=document.querySelector("[data-report]");
    grid.innerHTML="";
    [["Donations created",report.donations_created],["Confirmations",report.donations_confirmed],["Users registered",report.users_registered],["New NGOs",report.new_ngos],["New volunteers",report.new_volunteers]].forEach(function(item){
      const card=document.createElement("article");card.className="admin-card";card.innerHTML="<span>"+escapeHtml(item[0])+"</span><strong>"+item[1]+"</strong>";grid.appendChild(card);
    });
  }
  async function toggleUser(id,isActive){
    try{await window.FoodRescueApi.patch("/api/admin/users/"+id+"/active",{is_active:isActive},{authenticated:true});showAlert("User status updated.");await loadUsers();}
    catch(error){showAlert(error.message);}
  }
  async function verifyUser(id,isVerified){
    try{
      await window.FoodRescueApi.patch(
        "/api/admin/users/"+id+"/active",
        {is_active:true,is_verified:isVerified},
        {authenticated:true}
      );
      showAlert("User verification updated.");
      await loadUsers();
    }catch(error){showAlert(error.message);}
  }
  async function moderateDonation(id){
    try{await window.FoodRescueApi.patch("/api/admin/donations/"+id+"/moderate",{status:"cancelled"},{authenticated:true});showAlert("Donation cancelled safely.");await loadDonations();}
    catch(error){showAlert(error.message);}
  }
  async function verifyNgo(id,verified){
    try{await window.FoodRescueApi.patch("/api/admin/organizations/"+id+"/moderate",{is_verified:verified},{authenticated:true});showAlert("Organization verification updated.");await loadOrganizations();}
    catch(error){showAlert(error.message);}
  }
  document.querySelectorAll("[data-nav]").forEach(function(button){button.addEventListener("click",function(){
    activePanel=button.dataset.nav;
    document.querySelectorAll("[data-nav]").forEach(function(nav){nav.classList.toggle("is-active",nav===button);});
    document.querySelectorAll("[data-panel]").forEach(function(panel){panel.hidden=panel.dataset.panel!==activePanel;});
  });});
  document.querySelector("[data-users-table]").addEventListener("click",function(event){
    const toggle=event.target.closest("[data-toggle-user]");
    const verify=event.target.closest("[data-verify-user]");
    if(toggle)toggleUser(toggle.dataset.toggleUser,toggle.dataset.active==="true");
    if(verify)verifyUser(verify.dataset.verifyUser,verify.dataset.verified==="true");
  });
  document.querySelector("[data-donations-table]").addEventListener("click",function(event){const b=event.target.closest("[data-moderate-donation]");if(b)moderateDonation(b.dataset.moderateDonation);});
  document.querySelector("[data-organizations-table]").addEventListener("click",function(event){const b=event.target.closest("[data-verify-ngo]");if(b)verifyNgo(b.dataset.verifyNgo,b.dataset.verified==="true");});
  document.querySelector("[data-user-load]").addEventListener("click",function(){userPage=1;loadUsers();});
  document.querySelector("[data-donation-load]").addEventListener("click",function(){donationPage=1;loadDonations();});
  document.querySelector("[data-ngo-load]").addEventListener("click",loadOrganizations);
  document.querySelector("[data-report-load]").addEventListener("click",loadReport);
  document.querySelectorAll("[data-refresh]").forEach(function(button){button.addEventListener("click",loadOverview);});
  document.querySelectorAll("[data-logout]").forEach(function(button){button.addEventListener("click",function(){window.FoodRescueAuth.logout();window.location.replace("../login.html");});});

  (async function init(){
    try{
      const user=await window.FoodRescueAuth.me();
      if(user.role!=="admin"){window.location.replace("../login.html?reason=admin-required");return;}
      await Promise.all([loadOverview(),loadUsers(),loadDonations(),loadOrganizations(),loadReport()]);
      document.querySelector("[data-loading]").hidden=true;
      document.querySelector("[data-app]").hidden=false;
    }catch(error){window.location.replace("../login.html");}
  })();
})();
