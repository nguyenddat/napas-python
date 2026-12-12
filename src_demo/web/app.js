const $ = (id) => document.getElementById(id);
const money = (value) => new Intl.NumberFormat('vi-VN', {style: 'currency', currency: 'VND'}).format(value);
let user = null;
let recipients = [];
const labels = {SUBMITTING: 'Đang gửi / cần đối soát nếu kéo dài', RECEIVED: 'Đã tiếp nhận · Chờ xử lý', UNKNOWN: 'Chưa rõ kết quả · Đang giữ tiền', REJECTED: 'Bị từ chối · Đã giải phóng tiền'};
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
function showLogin() { user = null; $('dashboard').hidden = true; $('login-panel').hidden = false; $('account-cards').replaceChildren(); $('history-list').replaceChildren(); }
async function refresh() {
  const [accounts, history] = await Promise.all([api('accounts'), api('transfers')]);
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
    item.append(node('h3', money(transfer.amount) + ' → ' + transfer.recipient_name), node('span', labels[transfer.status], 'status ' + transfer.status), node('p', transfer.destination_bank + ' · ' + transfer.destination_number + ' · ' + new Date(transfer.created_at).toLocaleString('vi-VN')), node('p', transfer.detail));
    if(transfer.memo) item.append(node('p', transfer.memo));
    item.append(node('p', 'Lệnh demo: ' + transfer.id, 'history-id'));
    if(transfer.receipt_id) item.append(node('p', 'Hồ sơ NAPAS: ' + transfer.receipt_id, 'history-id'));
    $('history-list').append(item);
  }
}
async function enter(data) {
  user = data; $('password').value = ''; $('login-panel').hidden = true; $('dashboard').hidden = false;
  $('bank-name').textContent = user.bank; $('greeting').textContent = 'Xin chào, ' + user.name;
  recipients = await api('recipients'); $('recipient').replaceChildren();
  recipients.forEach((recipient, index) => {const option = node('option', recipient.name + ' · ' + recipient.bank + ' · ' + recipient.number); option.value = index; $('recipient').append(option);});
  await refresh();
}
$('login-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const button = event.submitter; button.disabled = true; notify('');
  try { await enter(await api('login', {method: 'POST', body: JSON.stringify({bank: $('bank').value, username: $('username').value, password: $('password').value})})); }
  catch(error) { notify(error.message); } finally { button.disabled = false; }
});
$('logout').addEventListener('click', async () => { try {await api('logout', {method: 'POST'}); showLogin(); $('transfer-form').reset(); notify('Đã đăng xuất.');} catch(error) {notify(error.message);} });
$('refresh').addEventListener('click', async () => {try {await refresh(); notify('Đã cập nhật số dư và lịch sử.');} catch(error) {notify(error.message);} });
$('new-transfer').addEventListener('click', () => {$('amount').value = ''; $('memo').value = ''; sessionStorage.removeItem('bank-demo-intent-' + user.id); notify('Nhập nội dung cho một lệnh mới.'); $('amount').focus();});
$('transfer-form').addEventListener('submit', async (event) => {
  event.preventDefault(); notify('');
  const recipient = recipients[Number($('recipient').value)];
  const payload = {account_id: Number($('source').value), destination_bank: recipient.bank, destination_number: recipient.number, amount: Number($('amount').value), memo: $('memo').value.trim()};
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
api('session').then(enter).catch(error => {showLogin(); if(error.message !== 'Vui lòng đăng nhập.') notify(error.message);});
