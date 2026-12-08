import { useState, useEffect } from 'react';
import {
  getShoppingLists, createShoppingList,
  updateShoppingList, deleteShoppingList,
} from '../services/api';

type ListItem = { name: string; checked: boolean; note?: string };
type ShoppingList = { id: string; name: string; items: ListItem[]; created_at?: string };

const TEMPLATE_LISTS = [
  { name: 'My Laptop Setup', items: ['Laptop', 'Mouse', 'Keyboard', 'Monitor', 'Headphones', 'Laptop Stand', 'USB Hub'] },
  { name: 'Home Entertainment', items: ['4K TV', 'Soundbar', 'Streaming Device', 'HDMI Cable', 'Wall Mount'] },
  { name: 'Work From Home', items: ['Webcam', 'Microphone', 'Desk Lamp', 'Ergonomic Chair', 'Phone Stand'] },
];

const cardStyle: React.CSSProperties = {
  background: 'var(--card-bg)',
  border: '1px solid var(--border)',
  borderRadius: 14,
  padding: 16,
};

export default function ListsPage() {
  const [lists, setLists] = useState<ShoppingList[]>([]);
  const [newName, setNewName] = useState('');
  const [loading, setLoading] = useState(false);
  const [activeList, setActiveList] = useState<string | null>(null);
  const [newItem, setNewItem] = useState('');
  const [error, setError] = useState('');

  const fetchLists = async () => {
    setLoading(true);
    try {
      const data = await getShoppingLists();
      setLists(data);
    } catch {
      setError('Could not load shopping lists right now.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchLists(); }, []);

  const handleCreate = async (name?: string, templateItems?: string[]) => {
    const listName = name || newName.trim();
    if (!listName) return;
    try {
      const items: ListItem[] = (templateItems || []).map(n => ({ name: n, checked: false }));
      const created = await createShoppingList(listName, items);
      setNewName('');
      setError('');
      if (created?.id) setActiveList(created.id);
      fetchLists();
    } catch {
      setError('Failed to create list. Please try again.');
    }
  };

  const toggleItem = async (list: ShoppingList, idx: number) => {
    const updated = list.items.map((item, i) =>
      i === idx ? { ...item, checked: !item.checked } : item
    );
    try {
      await updateShoppingList(list.id, { items: updated });
      setError('');
      fetchLists();
    } catch {
      setError('Failed to update item. Please try again.');
    }
  };

  const addItemToList = async (list: ShoppingList) => {
    if (!newItem.trim()) return;
    const updated = [...list.items, { name: newItem.trim(), checked: false }];
    try {
      await updateShoppingList(list.id, { items: updated });
      setNewItem('');
      setError('');
      fetchLists();
    } catch {
      setError('Failed to add item. Please try again.');
    }
  };

  const removeItem = async (list: ShoppingList, idx: number) => {
    const updated = list.items.filter((_, i) => i !== idx);
    try {
      await updateShoppingList(list.id, { items: updated });
      setError('');
      fetchLists();
    } catch {
      setError('Failed to remove item. Please try again.');
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteShoppingList(id);
      setError('');
      if (activeList === id) setActiveList(null);
      fetchLists();
    } catch {
      setError('Failed to delete list. Please try again.');
    }
  };

  const active = lists.find(l => l.id === activeList);

  return (
    <main className="page-container" style={{ maxWidth: 1000 }}>
      <h1 style={{ fontSize: 'clamp(22px, 5vw, 28px)', fontWeight: 800, marginBottom: 8 }}>Shopping Lists</h1>
      <p style={{ color: 'var(--text2)', fontSize: 14, marginBottom: 24 }}>
        Create and manage your shopping lists. Track what you need and what you have.
      </p>

      {error && (
        <div style={{ background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.25)', borderRadius: 8, padding: '10px 14px', marginBottom: 16, fontSize: 13, color: '#f87171' }}>
          {error}
        </div>
      )}

      <div className="split-sidebar-grid">
        {/* List sidebar */}
        <div>
          <div style={{ ...cardStyle, marginBottom: 16 }}>
            <h3 style={{ fontSize: 12, fontWeight: 700, margin: '0 0 10px', color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1 }}>New List</h3>
            <input
              value={newName}
              onChange={e => setNewName(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && handleCreate()}
              placeholder="List name…"
              className="input"
              style={{ marginBottom: 10, padding: '9px 12px', fontSize: 13 }}
            />
            <button onClick={() => handleCreate()} disabled={!newName.trim()} className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }}>
              + Create
            </button>
          </div>

          <div style={{ ...cardStyle, marginBottom: 16 }}>
            <h3 style={{ fontSize: 12, fontWeight: 700, margin: '0 0 10px', color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1 }}>Templates</h3>
            {TEMPLATE_LISTS.map(t => (
              <button
                key={t.name}
                onClick={() => handleCreate(t.name, t.items)}
                style={{
                  display: 'block', width: '100%', textAlign: 'left', padding: '8px 10px',
                  marginBottom: 6, background: 'var(--chip-bg)', border: '1px solid var(--border)',
                  borderRadius: 8, cursor: 'pointer', fontSize: 13, color: 'var(--text)',
                }}
              >
                📋 {t.name}
              </button>
            ))}
          </div>

          {loading && <p style={{ fontSize: 13, color: 'var(--text2)' }}>Loading lists…</p>}
          {lists.map(list => {
            const isActive = activeList === list.id;
            return (
              <button
                key={list.id}
                onClick={() => setActiveList(list.id)}
                style={{
                  display: 'block', width: '100%', textAlign: 'left', padding: '12px 14px',
                  marginBottom: 6, background: isActive ? 'rgba(99,102,241,0.18)' : 'var(--card-bg)',
                  border: `1px solid ${isActive ? 'rgba(99,102,241,0.6)' : 'var(--border)'}`,
                  borderRadius: 10, cursor: 'pointer', fontSize: 13, color: 'var(--text)',
                }}
              >
                <div style={{ fontWeight: 700, marginBottom: 2 }}>{list.name}</div>
                <div style={{ fontSize: 12, color: 'var(--text2)' }}>
                  {list.items?.filter(i => i.checked).length}/{list.items?.length || 0} done
                </div>
              </button>
            );
          })}
        </div>

        {/* Active list */}
        {active ? (
          <div style={{ ...cardStyle, padding: 20 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20, flexWrap: 'wrap', gap: 10 }}>
              <h2 style={{ margin: 0, fontSize: 20, fontWeight: 800 }}>{active.name}</h2>
              <button
                onClick={() => handleDelete(active.id)}
                style={{ background: 'rgba(239,68,68,0.15)', color: '#f87171', border: '1px solid rgba(239,68,68,0.3)', padding: '6px 14px', borderRadius: 8, cursor: 'pointer', fontSize: 12, fontWeight: 600 }}
              >
                Delete List
              </button>
            </div>

            <div style={{ marginBottom: 20 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 6 }}>
                <span style={{ color: 'var(--text2)' }}>Progress</span>
                <span style={{ fontWeight: 600 }}>{active.items?.filter(i => i.checked).length}/{active.items?.length || 0}</span>
              </div>
              <div style={{ height: 6, background: 'var(--chip-bg)', borderRadius: 3 }}>
                <div style={{
                  height: '100%', borderRadius: 3, background: '#6366f1',
                  width: `${active.items?.length ? (active.items.filter(i => i.checked).length / active.items.length) * 100 : 0}%`,
                  transition: 'width 0.3s ease',
                }} />
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 20 }}>
              {active.items?.map((item, i) => (
                <div key={i} style={{
                  display: 'flex', alignItems: 'center', gap: 10, padding: '10px 12px',
                  background: item.checked ? 'var(--green-bg)' : 'var(--surface2)',
                  borderRadius: 8,
                  border: `1px solid ${item.checked ? 'rgba(34,197,94,0.25)' : 'var(--border)'}`,
                }}>
                  <input
                    type="checkbox"
                    checked={item.checked}
                    onChange={() => toggleItem(active, i)}
                    style={{ width: 16, height: 16, cursor: 'pointer', accentColor: '#6366f1' }}
                  />
                  <span style={{
                    flex: 1, fontSize: 14, fontWeight: 500,
                    textDecoration: item.checked ? 'line-through' : 'none',
                    color: item.checked ? 'var(--text2)' : 'var(--text)',
                  }}>
                    {item.name}
                  </span>
                  <button
                    onClick={() => removeItem(active, i)}
                    style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text2)', fontSize: 16, padding: '0 4px' }}
                  >
                    ×
                  </button>
                </div>
              ))}
            </div>

            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <input
                value={newItem}
                onChange={e => setNewItem(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && addItemToList(active)}
                placeholder="Add an item…"
                className="input"
                style={{ flex: '1 1 180px', padding: '9px 12px', fontSize: 13 }}
              />
              <button onClick={() => addItemToList(active)} className="btn btn-primary">
                Add
              </button>
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text2)', fontSize: 14, background: 'var(--card-bg)', borderRadius: 14, border: '1.5px dashed var(--border2)' }}>
            <div style={{ textAlign: 'center', padding: 32 }}>
              <div style={{ fontSize: 40, marginBottom: 8 }}>📝</div>
              <p>Select a list or create one to get started.</p>
            </div>
          </div>
        )}
      </div>
    </main>
  );
}
