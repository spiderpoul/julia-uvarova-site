const form = document.querySelector('#book-form');
if (['localhost', '127.0.0.1'].includes(location.hostname)) document.querySelector('#preview-notice').hidden = false;
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;
  const button = form.querySelector('button');
  const status = document.querySelector('#form-status');
  button.disabled = true;
  status.className = '';
  status.textContent = 'Сохраняем заявку…';
  const data = Object.fromEntries(new FormData(form));
  data.consent = form.elements.consent.checked;
  data.autograph = form.elements.autograph.checked;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(form.action, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data), signal:controller.signal});
    const result = await response.json();
    if (!response.ok || result.ok !== true) throw new Error(result.error || 'Сервис временно недоступен.');
    status.textContent = 'Спасибо! Заявка сохранена. Я свяжусь с вами, когда книга выйдет.';
    form.reset();
  } catch (error) {
    status.className = 'error';
    status.textContent = 'Не удалось подтвердить сохранение. Попробуйте ещё раз — повторная отправка не создаст дубликат. Ваши поля сохранены на странице.';
  } finally { clearTimeout(timeout); button.disabled = false; }
});
