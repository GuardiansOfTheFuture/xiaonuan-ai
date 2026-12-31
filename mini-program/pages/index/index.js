import { healthCheck, getCharacters } from '../../utils/api';

Page({
  data: {
    backendOnline: false, loading: true, loadError: false,
    characters: [], activeId: '', activeName: '',
  },

  onShow() {
    this.checkHealth();
    this.loadCharacters();
  },

  async checkHealth() {
    try { await healthCheck(); this.setData({ backendOnline: true }); }
    catch { this.setData({ backendOnline: false }); }
  },

  async loadCharacters() {
    const request = this.request = (this.request || 0) + 1;
    this.setData({ loading: true, loadError: false });
    try {
      const data = await getCharacters();
      if (request !== this.request) return;
      const characters = (data.characters || []).filter(c => ['sweet', 'mature', 'pure', 'spicy'].includes(c.id));
      const id = wx.getStorageSync('character_id');
      const active = characters.find(c => c.id === id) || characters[0];
      if (active) wx.setStorageSync('character_id', active.id);
      this.setData({ characters, activeId: active?.id || '', activeName: active?.name || '', loading: false });
    } catch {
      if (request === this.request) this.setData({ loading: false, loadError: true });
    }
  },

  selectChar(e) {
    const active = this.data.characters.find(c => c.id === e.currentTarget.dataset.id);
    if (!active) return;
    wx.setStorageSync('character_id', active.id);
    this.setData({ activeId: active.id, activeName: active.name });
  },

  goChat() {
    if (this.data.activeId && !this.data.loading && !this.data.loadError) wx.switchTab({ url: '/pages/chat/chat' });
  },
});
