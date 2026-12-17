const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const script = html.match(/<script>([\s\S]*)<\/script>/)[1];

test('el formulario limita correo a 254 y contraseña a 128 caracteres', () => {
  const inputCorreo = html.match(/<input\b(?=[^>]*\bid="u")[^>]*>/);
  const inputPassword = html.match(/<input\b(?=[^>]*\bid="p")[^>]*>/);

  assert.ok(inputCorreo, 'No se encontró el campo de correo');
  assert.ok(inputPassword, 'No se encontró el campo de contraseña');

  assert.match(inputCorreo[0], /\btype="email"/);
  assert.match(inputCorreo[0], /\bmaxlength="254"/);

  assert.match(inputPassword[0], /\btype="password"/);
  assert.match(inputPassword[0], /\bmaxlength="128"/);
});

class FakeElement {
  constructor(id) {
    this.id = id;
    this.hidden = false;
    this.disabled = false;
    this.value = '';
    this.textContent = '';
    this.className = '';
    this.files = [];
    this.dataset = {};
    this.classList = {
      toggle: (name, enabled) => {
        this[name] = enabled;
      }
    };
  }

  addEventListener() {}
  append() {}
  appendChild() {}
  insertAdjacentHTML() {}
  replaceChildren() {}
}

function createPage(fetch) {
  const elements = new Map();
  const getElementById = id => {
    if (!elements.has(id)) elements.set(id, new FakeElement(id));
    return elements.get(id);
  };
  const document = {
    getElementById,
    createElement: tag => new FakeElement(tag),
    querySelectorAll: selector => selector === '.pantalla'
      ? ['login', 'mantenedor', 'cargas', 'ingreso'].map(getElementById)
      : []
  };
  const context = vm.createContext({
    document,
    fetch,
    window: { scrollTo() {} },
    FormData
  });
  vm.runInContext(script, context);
  vm.runInContext(
    "accessToken = 'access-anterior'; refreshToken = 'refresh-anterior';",
    context
  );
  return { context, elements };
}

function response(status, payload) {
  return {
    status,
    ok: status >= 200 && status < 300,
    headers: { get: () => null },
    json: async () => payload
  };
}

test('rota ambos tokens y repite la petición original exactamente una vez', async () => {
  const calls = [];
  const { context } = createPage(async (url, options) => {
    calls.push({
      url,
      options: { ...options, headers: { ...options.headers } }
    });
    if (calls.length === 1) return response(401, { code: 'token_not_valid' });
    if (calls.length === 2) {
      assert.equal(JSON.parse(options.body).refresh, 'refresh-anterior');
      return response(200, { access: 'access-nuevo', refresh: 'refresh-nuevo' });
    }
    return response(200, { result: 'ok' });
  });
  const options = {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Request': 'same' },
    body: '{"value":1}'
  };

  const result = await vm.runInContext(
    "apiRequest('/api/protected/', requestOptions, true)",
    Object.assign(context, { requestOptions: options })
  );

  assert.equal(result.result, 'ok');
  assert.equal(calls.length, 3);
  assert.equal(calls[0].url, 'http://127.0.0.1:8000/api/protected/');
  assert.equal(calls[1].url, 'http://127.0.0.1:8000/api/auth/refresh/');
  assert.equal(calls[2].url, calls[0].url);
  assert.equal(calls[0].options.method, calls[2].options.method);
  assert.equal(calls[0].options.body, calls[2].options.body);
  assert.equal(calls[0].options.headers['X-Request'], calls[2].options.headers['X-Request']);
  assert.equal(calls[0].options.headers.Authorization, 'Bearer access-anterior');
  assert.equal(calls[2].options.headers.Authorization, 'Bearer access-nuevo');
  assert.deepEqual(
    Array.from(vm.runInContext('[accessToken, refreshToken]', context)),
    ['access-nuevo', 'refresh-nuevo']
  );
});

test('dos peticiones simultáneas comparten el refresh y conservan la sesión', async () => {
  let refreshCalls = 0;
  let finishRefresh;
  let signalRefreshStarted;
  let signalInitialRequests;
  const initialRequestsReady = new Promise(resolve => {
    signalInitialRequests = resolve;
  });
  const refreshStarted = new Promise(resolve => {
    signalRefreshStarted = resolve;
  });
  const initialResponses = [];
  const accessHeaders = [];
  const { context, elements } = createPage(async (url, options) => {
    if (url.endsWith('/api/auth/refresh/')) {
      refreshCalls += 1;
      signalRefreshStarted();
      return new Promise(resolve => {
        finishRefresh = () => resolve(response(200, {
          access: 'access-nuevo',
          refresh: 'refresh-nuevo'
        }));
      });
    }

    accessHeaders.push(options.headers.Authorization);
    if (options.headers.Authorization === 'Bearer access-anterior') {
      return new Promise(resolve => {
        initialResponses.push(() => resolve(response(401, { code: 'token_not_valid' })));
        if (initialResponses.length === 2) signalInitialRequests();
      });
    }
    return response(200, { ok: true });
  });
  const requests = Promise.all([
    vm.runInContext("apiRequest('/api/protected/one/', {}, true)", context),
    vm.runInContext("apiRequest('/api/protected/two/', {}, true)", context)
  ]);

  await initialRequestsReady;
  initialResponses.forEach(resolve => resolve());
  await refreshStarted;
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(refreshCalls, 1);
  finishRefresh();

  const results = await requests;
  assert.equal(results.length, 2);
  assert.equal(refreshCalls, 1);
  assert.equal(accessHeaders.filter(header => header === 'Bearer access-nuevo').length, 2);
  assert.deepEqual(
    Array.from(vm.runInContext('[accessToken, refreshToken]', context)),
    ['access-nuevo', 'refresh-nuevo']
  );
  assert.notEqual(vm.runInContext("document.getElementById('login').activa", context), true);
  assert.equal(vm.runInContext("document.getElementById('login-msg').textContent", context), '');
});

test('un 401 tardío usa el access actualizado sin renovar otra vez', async () => {
  let refreshCalls = 0;
  let finishRefresh;
  let resolveSecond401;
  let signalRefreshStarted;
  let signalSecondRequest;
  const refreshStarted = new Promise(resolve => {
    signalRefreshStarted = resolve;
  });
  const secondRequestStarted = new Promise(resolve => {
    signalSecondRequest = resolve;
  });
  const { context } = createPage(async (url, options) => {
    if (url.endsWith('/api/auth/refresh/')) {
      refreshCalls += 1;
      signalRefreshStarted();
      return new Promise(resolve => {
        finishRefresh = () => resolve(response(200, {
          access: 'access-nuevo',
          refresh: 'refresh-nuevo'
        }));
      });
    }

    if (options.headers.Authorization === 'Bearer access-anterior') {
      if (url.endsWith('/api/protected/second/')) {
        signalSecondRequest();
        return new Promise(resolve => {
          resolveSecond401 = () => resolve(response(401, { code: 'token_not_valid' }));
        });
      }
      return response(401, { code: 'token_not_valid' });
    }
    return response(200, { ok: true });
  });

  const firstRequest = vm.runInContext(
    "apiRequest('/api/protected/first/', {}, true)",
    context
  );
  await refreshStarted;
  const secondRequest = vm.runInContext(
    "apiRequest('/api/protected/second/', {}, true)",
    context
  );
  await secondRequestStarted;
  finishRefresh();
  await firstRequest;
  resolveSecond401();

  const result = await secondRequest;
  assert.equal(result.ok, true);
  assert.equal(refreshCalls, 1);
});

test('solo renueva ante 401 con code token_not_valid', async () => {
  let callCount = 0;
  const { context } = createPage(async () => {
    callCount += 1;
    return response(401, { code: 'permission_denied', detail: 'No autorizado.' });
  });

  await assert.rejects(
    vm.runInContext("apiRequest('/api/protected/', {}, true)", context),
    error => error.status === 401
  );
  assert.equal(callCount, 1);
});

test('una renovación fallida o sin tokens utilizables vuelve al login y no reintenta', async t => {
  for (const refreshResult of [
    { status: 401, payload: { detail: 'refresh inválido' } },
    { status: 200, payload: { access: 'access-nuevo' } }
  ]) {
    await t.test(JSON.stringify(refreshResult), async () => {
      let callCount = 0;
      const { context, elements } = createPage(async () => {
        callCount += 1;
        if (callCount === 1) return response(401, { code: 'token_not_valid' });
        return response(refreshResult.status, refreshResult.payload);
      });

      await assert.rejects(
        vm.runInContext("apiRequest('/api/protected/', {}, true)", context),
        error => error.sessionExpired
          && error.message === 'Tu sesión expiró. Inicia sesión nuevamente.'
      );
      assert.equal(callCount, 2);
      assert.deepEqual(
        Array.from(vm.runInContext('[accessToken, refreshToken]', context)),
        [null, null]
      );
      assert.equal(elements.get('login-msg').textContent, 'Tu sesión expiró. Inicia sesión nuevamente.');
      assert.equal(elements.get('login').activa, true);
    });
  }
});

test('si la petición repetida devuelve 401 no inicia otro ciclo de renovación', async () => {
  let callCount = 0;
  const { context, elements } = createPage(async () => {
    callCount += 1;
    if (callCount === 1) return response(401, { code: 'token_not_valid' });
    if (callCount === 2) {
      return response(200, { access: 'access-nuevo', refresh: 'refresh-nuevo' });
    }
    return response(401, { code: 'token_not_valid' });
  });

  await assert.rejects(
    vm.runInContext("apiRequest('/api/protected/', {}, true)", context),
    error => error.sessionExpired
  );
  assert.equal(callCount, 3);
  assert.equal(elements.get('login-msg').textContent, 'Tu sesión expiró. Inicia sesión nuevamente.');
});

test('el logout usa el refresh rotado al reintentar', async () => {
  const calls = [];
  const { context } = createPage(async (url, options) => {
    calls.push({ url, body: options.body });
    if (calls.length === 1) return response(401, { code: 'token_not_valid' });
    if (calls.length === 2) {
      return response(200, { access: 'access-nuevo', refresh: 'refresh-nuevo' });
    }
    return response(200, { ok: true });
  });

  await vm.runInContext(
    "apiRequest('/api/auth/logout/', { method: 'POST', body: JSON.stringify({ refresh: refreshToken }) }, true)",
    context
  );

  assert.equal(calls.length, 3);
  assert.equal(JSON.parse(calls[0].body).refresh, 'refresh-anterior');
  assert.equal(JSON.parse(calls[2].body).refresh, 'refresh-nuevo');
});

test('los errores legibles no muestran campos internos ni JWT', async () => {
  const { context } = createPage(async () => response(400, {
    token_class: 'AccessToken',
    token_type: 'Bearer',
    detail: 'JWT eyJhbGci.eyJzdWI.abc123 access-anterior refresh-anterior'
  }));
  let error;

  try {
    await vm.runInContext("apiRequest('/api/protected/', {}, true)", context);
  } catch (caught) {
    error = caught;
  }

  assert.ok(error);
  assert.doesNotMatch(
    error.message,
    /token_class|token_type|AccessToken|Bearer|eyJhbGci|access-anterior|refresh-anterior/
  );
  assert.doesNotMatch(html, /\b(?:localStorage|sessionStorage)\b/);
});
