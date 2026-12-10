import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { writable } from 'svelte/store';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const api = vi.hoisted(() => ({
  loadPairingStatus: vi.fn(),
  loadPendingPairing: vi.fn(),
  startPairing: vi.fn(),
  completePairing: vi.fn(),
  cancelPairing: vi.fn(),
  forgetPairing: vi.fn(),
  pairingRequired: null as unknown as ReturnType<typeof writable<boolean>>
}));

vi.mock('../lib/api', async () => {
  const { writable: makeStore } = await import('svelte/store');
  api.pairingRequired = makeStore(false);
  return api;
});

import PairingPanel from './PairingPanel.svelte';

const unpaired = { required: true, paired: false, device: null };
const paired = { required: true, paired: true, device: { id: 'd1', label: 'Laptop', paired_at: 1, last_used_at: null } };

beforeEach(() => {
  vi.clearAllMocks();
  api.pairingRequired.set(false);
});

describe('browser on the home network', () => {
  it('shows nothing when pairing is not needed (the Brewie itself or a PC in development)', async () => {
    api.loadPairingStatus.mockResolvedValue({ required: false, paired: false, device: null });
    render(PairingPanel);
    await waitFor(() => expect(api.loadPairingStatus).toHaveBeenCalled());
    expect(screen.queryByRole('button', { name: /paired/i })).toBeNull();
  });

  it('pairs with the code from the touchscreen', async () => {
    api.loadPairingStatus.mockResolvedValueOnce(unpaired).mockResolvedValueOnce(paired);
    api.startPairing.mockResolvedValue('req-1');
    api.completePairing.mockResolvedValue(undefined);
    render(PairingPanel);

    await fireEvent.click(await screen.findByRole('button', { name: 'Not paired · view only' }));
    await fireEvent.click(screen.getByRole('button', { name: 'SHOW CODE' }));
    const pair = await screen.findByRole('button', { name: 'PAIR' });
    expect(pair).toHaveProperty('disabled', true);

    await fireEvent.input(screen.getByLabelText('Pairing code'), { target: { value: '123456' } });
    expect(pair).toHaveProperty('disabled', false);
    await fireEvent.click(pair);

    expect(api.completePairing).toHaveBeenCalledWith('req-1', '123456');
    expect(await screen.findByRole('button', { name: 'Paired' })).toBeTruthy();
  });

  it('shows the error for a wrong code and stays open', async () => {
    api.loadPairingStatus.mockResolvedValue(unpaired);
    api.startPairing.mockResolvedValue('req-1');
    api.completePairing.mockRejectedValue(new Error('Wrong pairing code'));
    render(PairingPanel);
    await fireEvent.click(await screen.findByRole('button', { name: 'Not paired · view only' }));
    await fireEvent.click(screen.getByRole('button', { name: 'SHOW CODE' }));
    await fireEvent.input(await screen.findByLabelText('Pairing code'), { target: { value: '000000' } });
    await fireEvent.click(screen.getByRole('button', { name: 'PAIR' }));
    expect(await screen.findByText('Wrong pairing code')).toBeTruthy();
    expect(screen.getByLabelText('Pairing code')).toBeTruthy();
  });

  it('opens by itself when the Brewie asks for pairing', async () => {
    api.loadPairingStatus.mockResolvedValue(unpaired);
    render(PairingPanel);
    await screen.findByRole('button', { name: 'Not paired · view only' });
    api.pairingRequired.set(true);
    expect(await screen.findByRole('dialog', { name: 'Pair this browser' })).toBeTruthy();
  });
});

describe('Brewie touchscreen', () => {
  it('shows the code for an open request and can cancel it', async () => {
    api.loadPendingPairing.mockResolvedValue({ request_id: 'r', label: 'iPad', code: '482913', expires_at: 0 });
    api.cancelPairing.mockResolvedValue(undefined);
    render(PairingPanel, { kiosk: true });
    expect(await screen.findByText(/482913/)).toBeTruthy();
    await fireEvent.click(screen.getByRole('button', { name: 'CANCEL' }));
    expect(api.cancelPairing).toHaveBeenCalled();
    await waitFor(() => expect(screen.queryByText(/482913/)).toBeNull());
  });

  it('never asks the touchscreen itself to pair', async () => {
    api.loadPendingPairing.mockResolvedValue(null);
    render(PairingPanel, { kiosk: true });
    await waitFor(() => expect(api.loadPendingPairing).toHaveBeenCalled());
    expect(api.loadPairingStatus).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: /paired/i })).toBeNull();
  });
});
