import { get } from 'svelte/store';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

type Sent = { method: string; url: string; headers: Record<string, string>; body: string | null };
type Reply = { status: number; body: unknown };

// Minimal XMLHttpRequest stand-in: records each request and answers it with
// the next queued reply.
const sent: Sent[] = [];
let replies: Reply[] = [];

class FakeXhr {
  readyState = 0;
  status = 0;
  statusText = '';
  responseText = '';
  onreadystatechange: (() => void) | null = null;
  onerror: (() => void) | null = null;
  private request: Sent = { method: '', url: '', headers: {}, body: null };

  open(method: string, url: string) { this.request = { method, url, headers: {}, body: null }; }
  setRequestHeader(name: string, value: string) { this.request.headers[name] = value; }
  send(body: string | null) {
    this.request.body = body;
    sent.push(this.request);
    const reply = replies.shift() || { status: 200, body: {} };
    queueMicrotask(() => {
      this.readyState = 4;
      this.status = reply.status;
      this.responseText = JSON.stringify(reply.body);
      this.onreadystatechange?.();
    });
  }
}

async function freshApi() {
  vi.resetModules();
  return import('./api');
}

beforeEach(() => {
  sent.length = 0;
  replies = [];
  window.localStorage.clear();
  vi.stubGlobal('XMLHttpRequest', FakeXhr);
});

afterEach(() => vi.unstubAllGlobals());

describe('pairing token', () => {
  it('sends no token header before pairing', async () => {
    const api = await freshApi();
    await api.loadMachineStatus().catch(() => undefined);
    expect(sent[0].headers['X-Brewie-Token']).toBeUndefined();
    expect(api.hasPairingToken()).toBe(false);
  });

  it('stores the token after pairing and sends it with later requests', async () => {
    const api = await freshApi();
    replies = [
      { status: 202, body: { data: { request_id: 'req-1' } } },
      { status: 200, body: { data: { token: 'secret-token' } } },
      { status: 200, body: {} }
    ];
    const requestId = await api.startPairing('Laptop');
    expect(requestId).toBe('req-1');
    await api.completePairing(requestId, ' 123456 ');
    expect(JSON.parse(sent[1].body!)).toEqual({ request_id: 'req-1', code: '123456' });
    expect(window.localStorage.getItem('brewie-pair-token')).toBe('secret-token');
    await api.loadMachineStatus().catch(() => undefined);
    expect(sent[2].headers['X-Brewie-Token']).toBe('secret-token');
  });

  it('reads an existing token from storage', async () => {
    window.localStorage.setItem('brewie-pair-token', 'saved');
    const api = await freshApi();
    expect(api.hasPairingToken()).toBe(true);
    await api.loadMachineStatus().catch(() => undefined);
    expect(sent[0].headers['X-Brewie-Token']).toBe('saved');
  });

  it('drops a token the Brewie no longer recognises', async () => {
    window.localStorage.setItem('brewie-pair-token', 'revoked');
    const api = await freshApi();
    replies = [{ status: 200, body: { data: { required: true, paired: false, device: null } } }];
    await api.loadPairingStatus();
    expect(api.hasPairingToken()).toBe(false);
    expect(window.localStorage.getItem('brewie-pair-token')).toBeNull();
  });

  it('forgets the token locally even if the Brewie cannot be reached', async () => {
    window.localStorage.setItem('brewie-pair-token', 'old');
    const api = await freshApi();
    replies = [{ status: 500, body: { error: 'down' } }];
    await expect(api.forgetPairing()).rejects.toThrow('down');
    expect(api.hasPairingToken()).toBe(false);
  });
});

describe('pairing required signal', () => {
  it('is raised when the Brewie answers pairing_required', async () => {
    const api = await freshApi();
    replies = [{ status: 401, body: { error: 'Pair this browser', code: 'pairing_required' } }];
    await expect(api.loadRuntimeStatus()).rejects.toThrow('Pair this browser');
    expect(get(api.pairingRequired)).toBe(true);
  });

  it('is not raised for other errors', async () => {
    const api = await freshApi();
    replies = [{ status: 403, body: { error: 'Changes require the Brewie same-host UI' } }];
    await expect(api.loadRuntimeStatus()).rejects.toThrow('same-host');
    expect(get(api.pairingRequired)).toBe(false);
  });

  it('is cleared after successful pairing', async () => {
    const api = await freshApi();
    api.pairingRequired.set(true);
    replies = [{ status: 200, body: { data: { token: 't' } } }];
    await api.completePairing('req', '000000');
    expect(get(api.pairingRequired)).toBe(false);
  });
});

describe('language preference on the Brewie', () => {
  it('does not ask an unpaired browser to pair just to store the language', async () => {
    const api = await freshApi();
    replies = [{ status: 401, body: { error: 'Pair first', code: 'pairing_required' } }];
    await expect(api.saveLanguagePreference('nl')).rejects.toThrow('Pair first');
    expect(get(api.pairingRequired)).toBe(false);
    expect(JSON.parse(sent[0].body!)).toEqual({ language: 'nl' });
  });

  it('reads the stored language and ignores anything else', async () => {
    const api = await freshApi();
    replies = [{ status: 200, body: { language: 'nl' } }, { status: 200, body: { selection: {} } }];
    expect(await api.loadLanguagePreference()).toBe('nl');
    expect(await api.loadLanguagePreference()).toBeNull();
  });
});
