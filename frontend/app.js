const money = value => "RWF " + Number(value || 0).toLocaleString("en-US", {maximumFractionDigits: 2});
let branches = [], products = [], customers = [], suppliers = [];
const branchId = () => Number(document.getElementById("branchSelect").value || 1);
async function api(path, options={}) {
  const response = await fetch("/api" + path, {headers:{"Content-Type":"application/json"}, credentials:"same-origin", ...options});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}
function showMessage(id, message, error=false) { const el=document.getElementById(id); el.textContent=message; el.className=error?"message error":"message"; }
function escapeHtml(value) { return String(value ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
async function loadBranches() {
  branches = await api("/branches");
  const select=document.getElementById("branchSelect");
  const current=select.value;
  select.innerHTML=branches.map(b=>`<option value="${b.id}">${escapeHtml(b.name)}</option>`).join("");
  if (current && branches.some(b=>String(b.id)===current)) select.value=current;
}
async function loadProducts() {
  products=await api(`/products?branch_id=${branchId()}`);
  document.getElementById("productCount").textContent=products.length;
  document.getElementById("productsBody").innerHTML=products.map(p=>`<tr><td><strong>${escapeHtml(p.name)}</strong></td><td>${escapeHtml(p.sku)}</td><td>${money(p.price)}</td><td>${money(p.cost_price)}</td><td>${p.stock}</td><td><div class="inline-edit"><input id="stock-${p.id}" type="number" min="0" value="${p.stock}"><button class="secondary small" onclick="saveStock(${p.id})">Save</button></div></td></tr>`).join("");
  const options=products.map(p=>`<option value="${p.id}">${escapeHtml(p.name)} — ${money(p.price)} (stock: ${p.stock})</option>`).join("");
  document.getElementById("saleProduct").innerHTML=options;
  document.getElementById("purchaseProduct").innerHTML=products.map(p=>`<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");
}
async function saveStock(id) { try { await api(`/products/${id}/stock`,{method:"PATCH",body:JSON.stringify({quantity:Number(document.getElementById(`stock-${id}`).value),branch_id:branchId()})}); await loadAll(); } catch(e){alert(e.message);} }
async function loadCustomers() {
  customers=await api("/customers");
  document.getElementById("saleCustomer").innerHTML='<option value="">Walk-in customer</option>'+customers.map(c=>`<option value="${c.id}">${escapeHtml(c.name)} · ${c.loyalty_points} points</option>`).join("");
  document.getElementById("customerList").innerHTML=customers.map(c=>`<div class="data-row"><span><strong>${escapeHtml(c.name)}</strong><small>${escapeHtml(c.phone||"No phone")}</small></span><b>${c.loyalty_points} pts</b></div>`).join("")||"<p class='muted'>No customers registered yet.</p>";
}
async function loadSuppliers() {
  suppliers=await api("/suppliers");
  document.getElementById("supplierList").innerHTML=suppliers.map(s=>`<div class="data-row"><span><strong>${escapeHtml(s.name)}</strong><small>${escapeHtml(s.phone||"No phone")}</small></span></div>`).join("")||"<p class='muted'>No suppliers registered yet.</p>";
  document.getElementById("purchaseSupplier").innerHTML=suppliers.map(s=>`<option value="${s.id}">${escapeHtml(s.name)}</option>`).join("");
}
async function loadSales() {
  const sales=await api(`/sales?branch_id=${branchId()}`);
  document.getElementById("salesList").innerHTML=sales.slice(0,8).map(s=>`<div class="data-row"><span><strong>Receipt FM-${String(s.id).padStart(6,"0")}</strong><small>${escapeHtml(s.customer_name)} · ${new Date(s.created_at).toLocaleString()}</small></span><b>${money(s.total)}</b></div>`).join("")||"<p class='muted'>No sales recorded for this branch yet.</p>";
}
async function loadReports() {
  const [report,all]=await Promise.all([api(`/reports/daily?branch_id=${branchId()}`),api("/reports/branches/daily")]);
  document.getElementById("revenue").textContent=money(report.revenue);
  document.getElementById("salesCount").textContent=report.sales_count;
  document.getElementById("reportBranch").textContent=branches.find(b=>b.id===branchId())?.name||"Selected branch";
  document.getElementById("allRevenue").textContent=money(all.total_revenue);
  document.getElementById("branchReportBody").innerHTML=all.branches.map(b=>`<tr><td><strong>${escapeHtml(b.branch_name)}</strong></td><td>${b.sales_count}</td><td>${money(b.revenue)}</td></tr>`).join("");
}
async function loadPurchaseOrders() {
  const orders=await api("/purchase-orders");
  const selected=orders.filter(o=>o.branch_id===branchId());
  document.getElementById("purchaseList").innerHTML=selected.map(o=>`<div class="data-row"><span><strong>PO-${String(o.id).padStart(5,"0")} · ${escapeHtml(o.supplier_name)}</strong><small>${o.items.map(i=>`${escapeHtml(i.product_name)} × ${i.quantity}`).join(", ")} · ${money(o.total)}</small></span><span class="order-status">${o.status==="received"?"Received":`<button class="secondary small" onclick="receiveOrder(${o.id})">Mark received</button>`}</span></div>`).join("")||"<p class='muted'>No purchase orders for this branch.</p>";
}
async function receiveOrder(id) { try { await api(`/purchase-orders/${id}/receive`,{method:"POST"}); showMessage("purchaseMessage","Purchase order received. Branch stock has been updated."); await loadAll(); } catch(e){showMessage("purchaseMessage",e.message,true);} }
async function loadAll() { try { await Promise.all([loadProducts(),loadCustomers(),loadSuppliers(),loadSales(),loadReports(),loadPurchaseOrders()]); } catch(e){console.error(e); } }

document.getElementById("branchSelect").addEventListener("change",loadAll);
document.getElementById("saleForm").addEventListener("submit",async e=>{
  e.preventDefault();
  try {
    const customerId=document.getElementById("saleCustomer").value;
    const result=await api("/sales",{method:"POST",body:JSON.stringify({branch_id:branchId(),customer_id:customerId?Number(customerId):null,customer_name:"Walk-in customer",items:[{product_id:Number(document.getElementById("saleProduct").value),quantity:Number(document.getElementById("saleQty").value)}]})});
    showMessage("saleMessage",`Sale completed. Receipt ${result.receipt_number}; ${result.loyalty_points_earned} loyalty points earned.`); displayReceipt(result); e.target.reset(); document.getElementById("saleQty").value=1; await loadAll();
  } catch(err){showMessage("saleMessage",err.message,true);}
});
document.getElementById("productForm").addEventListener("submit",async e=>{
  e.preventDefault(); const body=Object.fromEntries(new FormData(e.target).entries()); body.price=Number(body.price);body.cost_price=Number(body.cost_price);body.stock=Number(body.stock);body.branch_id=branchId();
  try{await api("/products",{method:"POST",body:JSON.stringify(body)});showMessage("productMessage","Product added to this branch.");e.target.reset();await loadAll();}catch(err){showMessage("productMessage",err.message,true);}
});
document.getElementById("customerForm").addEventListener("submit",async e=>{e.preventDefault();const body=Object.fromEntries(new FormData(e.target).entries());try{await api("/customers",{method:"POST",body:JSON.stringify(body)});showMessage("customerMessage","Customer registered successfully.");e.target.reset();await loadCustomers();}catch(err){showMessage("customerMessage",err.message,true);}});
document.getElementById("supplierForm").addEventListener("submit",async e=>{e.preventDefault();const body=Object.fromEntries(new FormData(e.target).entries());try{await api("/suppliers",{method:"POST",body:JSON.stringify(body)});showMessage("supplierMessage","Supplier added successfully.");e.target.reset();await loadSuppliers();}catch(err){showMessage("supplierMessage",err.message,true);}});
document.getElementById("purchaseForm").addEventListener("submit",async e=>{e.preventDefault();const body=Object.fromEntries(new FormData(e.target).entries());body.supplier_id=Number(body.supplier_id);body.branch_id=branchId();body.items=[{product_id:Number(body.product_id),quantity:Number(body.quantity),unit_cost:Number(body.unit_cost)}];delete body.product_id;delete body.quantity;delete body.unit_cost;try{await api("/purchase-orders",{method:"POST",body:JSON.stringify(body)});showMessage("purchaseMessage","Purchase order created. Receive it when the delivery arrives.");e.target.reset();await loadPurchaseOrders();}catch(err){showMessage("purchaseMessage",err.message,true);}});

function displayReceipt(receipt) {
  const dateText=new Date(receipt.created_at+(receipt.created_at.endsWith("Z")?"":"Z")).toLocaleString();
  const rows=receipt.items.map(item=>`<tr><td>${escapeHtml(item.product_name)}</td><td class="receipt-number">${item.quantity}</td><td class="receipt-number">${money(item.unit_price)}</td><td class="receipt-number">${money(item.line_total)}</td></tr>`).join("");
  document.getElementById("receiptContent").innerHTML=`<div class="receipt-heading"><h2>FRESHMART</h2><p>SALES RECEIPT</p></div><div class="receipt-meta"><p><strong>Receipt:</strong> ${escapeHtml(receipt.receipt_number)}</p><p><strong>Branch:</strong> ${escapeHtml(receipt.branch_name)}</p><p><strong>Date:</strong> ${escapeHtml(dateText)}</p><p><strong>Customer:</strong> ${escapeHtml(receipt.customer_name)}</p></div><div class="table-wrap"><table class="receipt-table"><thead><tr><th>Item</th><th>Qty</th><th>Unit price</th><th>Amount</th></tr></thead><tbody>${rows}</tbody></table></div><div class="receipt-total"><span>TOTAL</span><strong>${money(receipt.total)}</strong></div><p class="receipt-thanks">Thank you for shopping with FreshMart!</p>`;
  document.getElementById("receiptDialog").showModal();
}
function printReceipt(){window.print();}
document.getElementById("closeReceipt").addEventListener("click",()=>document.getElementById("receiptDialog").close());
function showAuth(mode="login") {
  document.getElementById("authScreen").hidden=false;
  document.getElementById("appShell").hidden=true;
  document.getElementById("loginForm").hidden=mode!=="login";
  document.getElementById("signupForm").hidden=mode!=="signup";
  document.getElementById("showLogin").classList.toggle("active",mode==="login");
  document.getElementById("showSignup").classList.toggle("active",mode==="signup");
}
async function enterDashboard(user) {
  document.getElementById("authScreen").hidden=true;
  document.getElementById("appShell").hidden=false;
  document.getElementById("signedInUser").textContent=`Signed in: ${user.name}`;
  await loadBranches();
  await loadAll();
}
document.getElementById("showLogin").addEventListener("click",()=>showAuth("login"));
document.getElementById("showSignup").addEventListener("click",()=>showAuth("signup"));
document.getElementById("loginForm").addEventListener("submit",async e=>{
  e.preventDefault();
  const body=Object.fromEntries(new FormData(e.target).entries());
  try{const user=await api("/auth/login",{method:"POST",body:JSON.stringify(body)});e.target.reset();document.getElementById("loginMessage").textContent="";await enterDashboard(user);}
  catch(err){showMessage("loginMessage",err.message,true);}
});
document.getElementById("signupForm").addEventListener("submit",async e=>{
  e.preventDefault();
  const body=Object.fromEntries(new FormData(e.target).entries());
  try{const user=await api("/auth/signup",{method:"POST",body:JSON.stringify(body)});e.target.reset();document.getElementById("signupMessage").textContent="";await enterDashboard(user);}
  catch(err){showMessage("signupMessage",err.message,true);}
});
document.getElementById("logoutButton").addEventListener("click",async()=>{
  try{await api("/auth/logout");showAuth("login");}catch(err){alert(err.message);}
});
(async()=>{
  try{
    const response=await fetch("/api/auth/me",{credentials:"same-origin"});
    if(response.ok){const user=await response.json();await enterDashboard(user);}
    else showAuth("login");
  }catch(error){console.error("FreshMart initialization failed",error);showAuth("login");}
})();
