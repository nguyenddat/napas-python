const $ = (id) => document.getElementById(id);
const money = (value) => new Intl.NumberFormat('vi-VN', {style: 'currency', currency: 'VND'}).format(value);
let user = null;
const labels = {SUBMITTING: 'Đang gửi / cần đối soát nếu kéo dài', RECEIVED: 'NAPAS đã tiếp nhận · Chờ kết quả', UNKNOWN: 'Chưa rõ kết quả · Đang giữ tiền', REJECTED: 'Bị từ chối · Đã giải phóng tiền'};
const outcomes = {ACCEPTED: 'Thành công · Người nhận đã được ghi có', REJECTED: 'NAPAS/ngân hàng nhận từ chối · Đã giải phóng tiền'};
function node(tag, text, className) { const item = document.createElement(tag); item.textContent = text; if(className) item.className = className; return item; }
function notify(text) { $('feedback').textContent = text; }
async function api(path, options = {}) {
  const response = await fetch('/api/' + path, {...options, headers: {'Content-Type': 'application/json', ...(user ? {'X-CSRF-Token': user.csrf} : {}), ...options.headers}});
  const data = await response.json();
  if (!response.ok) {
    if(response.status === 401) showLogin();
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Dữ liệu không hợp lệ. Kiểm tra các trường và thử lại.');
  }
  return data;
}
function showLogin() { user = null; $('dashboard').hidden = true; $('login-panel').hidden = false; $('account-cards').replaceChildren(); $('history-list').replaceChildren(); $('incoming-list').replaceChildren(); }
async function refresh() {
  const [accounts, history, incoming] = await Promise.all([api('accounts'), api('transfers'), api('incoming')]);
  const selected = $('source').value;
  $('account-cards').replaceChildren(); $('source').replaceChildren();
  for (const account of accounts) {
    const card = node('article', '', 'account');
    card.append(node('small', account.bank + ' · ' + account.number), node('div', money(account.available), 'balance'), node('div', 'Số dư khả dụng', 'muted'), node('p', 'Số dư sổ: ' + money(account.balance) + ' · Giữ chỗ: ' + money(account.held), 'muted'));
    $('account-cards').append(card);
    const option = node('option', account.number + ' · ' + money(account.available)); option.value = account.id; $('source').append(option);
  }
  if ([...$('source').options].some(option => option.value === selected)) $('source').value = selected;
  $('history-list').replaceChildren();
  if (!history.length) $('history-list').append(node('p', 'Chưa có lệnh chuyển tiền.', 'muted'));
  for(const transfer of history) {
    const item = node('article', '', 'history-item');
    const state = transfer.payment_status || transfer.status;
    item.append(node('h3', money(transfer.amount) + ' → ' + transfer.recipient_name), node('span', outcomes[transfer.payment_status] || labels[transfer.status], 'status ' + state), node('p', transfer.destination_bank + ' · ' + transfer.destination_number + ' · ' + new Date(transfer.created_at).toLocaleString('vi-VN')), node('p', transfer.detail));
    if(transfer.memo) item.append(node('p', transfer.memo));
    item.append(node('p', 'Lệnh ngân hàng: ' + transfer.id, 'history-id'));
    if(transfer.receipt_id) item.append(node('p', 'Hồ sơ NAPAS: ' + transfer.receipt_id, 'history-id'));
    if(transfer.payment_id) item.append(node('p', 'Giao dịch NAPAS: ' + transfer.payment_id, 'history-id'));
    $('history-list').append(item);
  }
  $('incoming-list').replaceChildren();
  if (!incoming.length) $('incoming-list').append(node('p', 'Chưa có tiền đến.', 'muted'));
  for(const credit of incoming) {
    const item = node('article', '', 'history-item');
    item.append(node('h3', '+' + money(credit.amount) + ' ← ' + (credit.debtor_name || credit.source_number)), node('span', credit.status === 'ACCEPTED' ? 'Đã ghi có' : 'Từ chối · ' + credit.reason, 'status ' + credit.status), node('p', credit.source_bank + ' · ' + credit.source_number + ' → ' + credit.destination_number + ' · ' + new Date(credit.created_at).toLocaleString('vi-VN')));
    if(credit.memo) item.append(node('p', credit.memo));
    item.append(node('p', 'Giao dịch NAPAS: ' + credit.payment_id, 'history-id'));
    $('incoming-list').append(item);
  }
}
async function enter(data) {
  user = data; $('password').value = ''; $('login-panel').hidden = true; $('dashboard').hidden = false;
  $('bank-name').textContent = user.bank; $('greeting').textContent = 'Xin chào, ' + user.name;
  await refresh();
}
$('login-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const button = event.submitter; button.disabled = true; notify('');
  try { await enter(await api('login', {method: 'POST', body: JSON.stringify({username: $('username').value, password: $('password').value})})); }
  catch(error) { notify(error.message); } finally { button.disabled = false; }
});
$('logout').addEventListener('click', async () => { try {await api('logout', {method: 'POST'}); showLogin(); $('transfer-form').reset(); notify('Đã đăng xuất.');} catch(error) {notify(error.message);} });
$('refresh').addEventListener('click', async () => {try {await refresh(); notify('Đã cập nhật số dư và lịch sử.');} catch(error) {notify(error.message);} });
$('new-transfer').addEventListener('click', () => {$('amount').value = ''; $('memo').value = ''; sessionStorage.removeItem('bank-demo-intent-' + user.id); notify('Nhập nội dung cho một lệnh mới.'); $('amount').focus();});
$('transfer-form').addEventListener('submit', async (event) => {
  event.preventDefault(); notify('');
  const payload = {account_id: Number($('source').value), destination_bank: $('destination-bank').value, destination_number: $('destination-number').value.trim(), recipient_name: $('recipient-name').value.trim(), amount: Number($('amount').value), memo: $('memo').value.trim()};
  const key = 'bank-demo-intent-' + user.id;
  const fingerprint = JSON.stringify(payload);
  let intent;
  try {intent = JSON.parse(sessionStorage.getItem(key));} catch {intent = null;}
  if(!intent || intent.fingerprint !== fingerprint) intent = {fingerprint, request_id: crypto.randomUUID()};
  sessionStorage.setItem(key, JSON.stringify(intent));
  $('transfer-fields').disabled = true;
  try {const result = await api('transfers', {method: 'POST', body: JSON.stringify({...payload, request_id: intent.request_id})}); notify(result.detail); await refresh();}
  catch(error) {notify(error.message + '\nNếu mất kết nối, tải lại lịch sử trước khi tạo lệnh mới. Gửi lại cùng nội dung dùng cùng mã yêu cầu.');}
  finally {$('transfer-fields').disabled = false;}
});
setInterval(() => { if(user && !document.hidden) refresh().catch(() => {}); }, 5000);
api('bank').then(bank => {
  document.title = bank.name + ' · NAPAS'; $('brand-code').textContent = bank.code; $('bank-title').textContent = bank.name;
  $('login-bank').textContent = 'Đăng nhập tài khoản ' + bank.code + '.';
  for (const code of bank.counterparties) { const option = node('option', code); option.value = code; $('destination-bank').append(option); }
}).catch(() => {});
api('session').then(enter).catch(error => {showLogin(); if(error.message !== 'Vui lòng đăng nhập.') notify(error.message);});
