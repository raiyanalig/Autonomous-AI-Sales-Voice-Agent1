import { useCallback, useEffect, useState } from 'react';
import { Brain, Plus, RefreshCw, Trash2, Users } from 'lucide-react';
import {
  createCustomer,
  deleteCustomerMemories,
  getCustomerMemories,
  listCustomers,
} from '../services/salespilotApi';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

export function CustomersPage() {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [form, setForm] = useState({ full_name: '', email: '', phone_number: '', company_name: '' });
  const [saving, setSaving] = useState(false);

  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [memories, setMemories] = useState([]);
  const [loadingMemory, setLoadingMemory] = useState(false);

  const fetchCustomers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listCustomers();
      setCustomers(data.customers || []);
    } catch (err) {
      setError(err?.message || 'Unable to load customers.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchCustomers();
  }, [fetchCustomers]);

  async function handleCreate(e) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await createCustomer({
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        phone_number: form.phone_number.trim() || null,
        company_name: form.company_name.trim() || null,
      });
      setForm({ full_name: '', email: '', phone_number: '', company_name: '' });
      await fetchCustomers();
    } catch (err) {
      setError(err?.message || 'Failed to create customer.');
    } finally {
      setSaving(false);
    }
  }

  async function inspectMemory(customer) {
    setSelectedCustomer(customer);
    setLoadingMemory(true);
    try {
      const res = await getCustomerMemories(customer.id);
      setMemories(res.facts || res.memories || []);
    } catch {
      setMemories([]);
    } finally {
      setLoadingMemory(false);
    }
  }

  async function clearMemory(customerId) {
    try {
      await deleteCustomerMemories(customerId);
      setMemories([]);
    } catch (err) {
      setError(err?.message || 'Failed to clear customer memory.');
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader
          title="Add Customer"
          description="Create a tenant-scoped customer record in PostgreSQL"
        />
        <CardContent>
          <form onSubmit={handleCreate} className="grid grid-cols-1 gap-3 sm:grid-cols-5">
            <input
              type="text"
              required
              placeholder="Full name"
              value={form.full_name}
              onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="email"
              required
              placeholder="Email address"
              value={form.email}
              onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="Company"
              value={form.company_name}
              onChange={(e) => setForm((p) => ({ ...p, company_name: e.target.value }))}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="Phone (optional)"
              value={form.phone_number}
              onChange={(e) => setForm((p) => ({ ...p, phone_number: e.target.value }))}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <Button type="submit" disabled={saving}>
              <Plus className="h-4 w-4" />
              {saving ? 'Saving...' : 'Add Customer'}
            </Button>
          </form>
          {error ? <p className="mt-2 text-xs text-rose-600">{error}</p> : null}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title={`Customers (${customers.length})`}
            description="Select a customer to inspect long-term conversational memory"
            action={
              <Button variant="secondary" size="sm" onClick={fetchCustomers} disabled={loading}>
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
                Refresh
              </Button>
            }
          />
          <CardContent>
            {customers.length === 0 ? (
              <div className="flex flex-col items-center py-8 text-center text-xs text-slate-500">
                <Users className="mb-2 h-6 w-6 text-slate-400" />
                No customers found yet. Create one above or start a conversation.
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {customers.map((c) => (
                  <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                    <div>
                      <p className="font-medium text-slate-900">
                        {c.full_name} {c.company_name ? `— ${c.company_name}` : ''}
                      </p>
                      <p className="text-xs text-slate-500">
                        {c.email || 'No email'} {c.company_size ? `• Team size: ${c.company_size}` : ''}
                      </p>
                    </div>
                    <Button variant="secondary" size="sm" onClick={() => inspectMemory(c)}>
                      <Brain className="h-3.5 w-3.5" />
                      Memory
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            title="Customer Memory"
            description={selectedCustomer ? selectedCustomer.full_name : 'Select a customer'}
            action={
              selectedCustomer ? (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => clearMemory(selectedCustomer.id)}
                  title="Forget stored customer facts"
                >
                  <Trash2 className="h-3.5 w-3.5 text-rose-600" />
                </Button>
              ) : null
            }
          />
          <CardContent>
            {!selectedCustomer ? (
              <p className="text-xs text-slate-500">Click Memory on any customer row.</p>
            ) : loadingMemory ? (
              <p className="text-xs text-slate-500">Loading memory facts...</p>
            ) : memories.length === 0 ? (
              <p className="text-xs text-slate-500">No active memory facts recorded yet.</p>
            ) : (
              <div className="space-y-2">
                {memories.map((m) => (
                  <div key={m.id} className="rounded-lg bg-slate-50 p-2.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-800">{m.memory_key}</span>
                      <StatusBadge variant="info" label={`${Math.round((m.confidence_score || 0) * 100)}%`} />
                    </div>
                    <p className="mt-1 text-slate-700">{String(m.memory_value)}</p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
