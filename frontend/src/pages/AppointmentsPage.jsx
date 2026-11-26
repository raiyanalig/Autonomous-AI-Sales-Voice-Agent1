import { useCallback, useEffect, useState } from 'react';
import { CalendarCheck, CalendarPlus, RefreshCw, XCircle } from 'lucide-react';
import {
  checkAppointmentAvailability,
  createAppointment,
  listAppointments,
  listCustomers,
  updateAppointment,
} from '../services/salespilotApi';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

function defaultTomorrowSlot() {
  const d = new Date(Date.now() + 24 * 60 * 60 * 1000);
  d.setUTCHours(11, 0, 0, 0);
  return d.toISOString().slice(0, 16);
}

export function AppointmentsPage() {
  const [appointments, setAppointments] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [availabilityMsg, setAvailabilityMsg] = useState(null);

  const [customerId, setCustomerId] = useState('');
  const [title, setTitle] = useState('SalesPilot AI Product Demo');
  const [startLocal, setStartLocal] = useState(defaultTomorrowSlot);
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [apptRes, custRes] = await Promise.all([listAppointments(), listCustomers()]);
      setAppointments(apptRes.appointments || []);
      const custList = custRes.customers || [];
      setCustomers(custList);
      if (custList.length > 0 && !customerId) {
        setCustomerId(custList[0].id);
      }
    } catch (err) {
      setError(err?.message || 'Unable to load appointments.');
    } finally {
      setLoading(false);
    }
  }, [customerId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  function toUtcIso(dtLocal) {
    return new Date(`${dtLocal}:00Z`).toISOString();
  }

  async function handleCheckAvailability() {
    setError(null);
    setAvailabilityMsg(null);
    try {
      const res = await checkAppointmentAvailability({
        start_time: toUtcIso(startLocal),
        duration_minutes: 30,
      });
      setAvailabilityMsg(
        res.is_available
          ? `Slot ${new Date(res.requested_start).toUTCString()} is available.`
          : `Unavailable: ${res.conflict_reason}`
      );
    } catch (err) {
      setError(err?.message || 'Failed to check availability.');
    }
  }

  async function handleBook(e) {
    e.preventDefault();
    if (!customerId) {
      setError('Select a customer first.');
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await createAppointment({
        customer_id: customerId,
        title: title.trim(),
        start_time: toUtcIso(startLocal),
        duration_minutes: 30,
        confirmed,
      });
      setConfirmed(false);
      setAvailabilityMsg('Appointment booked in PostgreSQL.');
      await loadData();
    } catch (err) {
      setError(err?.message || 'Booking failed.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCancel(id) {
    try {
      await updateAppointment(id, { status: 'CANCELLED' });
      await loadData();
    } catch (err) {
      setError(err?.message || 'Failed to cancel appointment.');
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader
          title="Schedule Appointment (UTC)"
          description="Verify slot availability and require explicit customer confirmation before booking"
        />
        <CardContent className="space-y-3">
          <form onSubmit={handleBook} className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <select
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Select customer...</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name}
                </option>
              ))}
            </select>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="datetime-local"
              required
              value={startLocal}
              onChange={(e) => setStartLocal(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="flex items-center gap-2">
              <Button type="button" variant="secondary" size="sm" onClick={handleCheckAvailability}>
                Check Slot
              </Button>
              <Button type="submit" size="sm" disabled={submitting || !confirmed}>
                <CalendarPlus className="h-4 w-4" />
                Book
              </Button>
            </div>
          </form>
          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
              className="rounded border-slate-300"
            />
            Customer explicitly confirmed this date and time (UTC)
          </label>
          {availabilityMsg ? <p className="text-xs text-emerald-700">{availabilityMsg}</p> : null}
          {error ? <p className="text-xs text-rose-600">{error}</p> : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader
          title={`Appointments (${appointments.length})`}
          description="All tenant-scoped scheduled, completed, and cancelled meetings"
          action={
            <Button variant="secondary" size="sm" onClick={loadData} disabled={loading}>
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </Button>
          }
        />
        <CardContent>
          {appointments.length === 0 ? (
            <div className="flex flex-col items-center py-8 text-center text-xs text-slate-500">
              <CalendarCheck className="mb-2 h-6 w-6 text-slate-400" />
              No appointments scheduled yet.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {appointments.map((appt) => (
                <div key={appt.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                  <div>
                    <p className="font-medium text-slate-900">{appt.title}</p>
                    <p className="text-xs text-slate-500">
                      {new Date(appt.start_time).toUTCString()} →{' '}
                      {new Date(appt.end_time).toLocaleTimeString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge
                      variant={
                        appt.status === 'CANCELLED'
                          ? 'danger'
                          : appt.status === 'COMPLETED'
                          ? 'success'
                          : 'info'
                      }
                      label={appt.status}
                    />
                    {appt.status === 'SCHEDULED' ? (
                      <Button variant="ghost" size="sm" onClick={() => handleCancel(appt.id)}>
                        <XCircle className="h-4 w-4 text-rose-600" />
                        Cancel
                      </Button>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
