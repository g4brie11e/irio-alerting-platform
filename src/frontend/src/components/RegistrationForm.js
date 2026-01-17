import React, { useState } from 'react';
import axios from 'axios';

function RegistrationForm({ onSuccess }) {
  const [formData, setFormData] = useState({
    serviceDiscoveryUrl: '',
    alertEndpoint: '',
    probingFrequency: '',
    incidentCooldown: '',
    timeoutThreshold: '',
    incidentSpecs: []
  });

  const [incidentForm, setIncidentForm] = useState({
    name: '',
    severity: '',
    minAffectedInstances: '',
    incidentType: 'latency',
    sampleSize: '',
    percent: '',
    latencyThreshold: '',
    badResponseCodes: ''
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value === '' ? '' : (isNaN(value) ? value : Number(value))
    }));
  };

  const handleIncidentChange = (e) => {
    const { name, value } = e.target;
    setIncidentForm(prev => ({
      ...prev,
      [name]: value === '' ? '' : (isNaN(value) ? value : Number(value))
    }));
  };

  // Validate bad response codes format: CSV of integers or ranges "start-end"
  const isValidBadCodes = (input) => {
    if (!input || input.trim() === '') return true; // will apply default later
    const tokens = input.split(',').map(t => t.trim()).filter(Boolean);
    if (tokens.length === 0) return false;
    const inRange = (n) => Number.isInteger(n) && n >= 100 && n <= 599;
    for (const t of tokens) {
      if (t.includes('-')) {
        const parts = t.split('-');
        if (parts.length !== 2) return false;
        const start = Number(parts[0].trim());
        const end = Number(parts[1].trim());
        if (!Number.isInteger(start) || !Number.isInteger(end)) return false;
        if (start > end) return false;
        if (!inRange(start) || !inRange(end)) return false;
      } else {
        const n = Number(t);
        if (!Number.isInteger(n) || !inRange(n)) return false;
      }
    }
    return true;
  };

  const addIncident = () => {
    if (!incidentForm.name) {
      setError('Incident name is required');
      return;
    }
    // Validate bad codes input when applicable
    if (incidentForm.incidentType === 'bad_codes') {
      if (incidentForm.badResponseCodes !== '' && !isValidBadCodes(incidentForm.badResponseCodes)) {
        setError("Bad Response Codes must be CSV of codes or ranges like '500-599,404'.");
        return;
      }
    }
    // Determine default percent based on incident type
    let defaultPercent = 95;  // latency: high percentile (95th)
    if (incidentForm.incidentType === 'bad_codes' || incidentForm.incidentType === 'timeout') {
      defaultPercent = 5;  // bad_codes/timeout: low threshold (5%)
    }
    
    const incidentWithDefaults = {
      ...incidentForm,
      severity: incidentForm.severity === '' ? 1 : incidentForm.severity,
      minAffectedInstances: incidentForm.minAffectedInstances === '' ? 1 : incidentForm.minAffectedInstances,
      sampleSize: incidentForm.sampleSize === '' ? 5 : incidentForm.sampleSize,
      percent: incidentForm.percent === '' ? defaultPercent : incidentForm.percent,
      latencyThreshold: incidentForm.latencyThreshold === '' ? 1000 : incidentForm.latencyThreshold,
      badResponseCodes: incidentForm.badResponseCodes === '' ? '500-599,404' : incidentForm.badResponseCodes,
    };
    setFormData(prev => ({
      ...prev,
      incidentSpecs: [...prev.incidentSpecs, incidentWithDefaults]
    }));
    setIncidentForm({
      name: '',
      severity: '',
      minAffectedInstances: '',
      incidentType: 'latency',
      sampleSize: '',
      percent: '',
      latencyThreshold: '',
      badResponseCodes: ''
    });
    setError('');
  };

  const removeIncident = (index) => {
    setFormData(prev => ({
      ...prev,
      incidentSpecs: prev.incidentSpecs.filter((_, i) => i !== index)
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    if (!formData.serviceDiscoveryUrl || !formData.alertEndpoint) {
      setError('Service Discovery URL and Alert Endpoint are required');
      setLoading(false);
      return;
    }

    if (formData.incidentSpecs.length === 0) {
      setError('At least one incident spec is required');
      setLoading(false);
      return;
    }

    try {
      const submitData = {
        ...formData,
        probingFrequency: formData.probingFrequency === '' ? 60 : formData.probingFrequency,
        incidentCooldown: formData.incidentCooldown === '' ? 300 : formData.incidentCooldown,
        timeoutThreshold: formData.timeoutThreshold === '' ? 30 : formData.timeoutThreshold,
      };
      const response = await axios.post('/api/register', submitData);
      if (response.status === 201) {
        setSuccess(`User registered successfully! User ID: ${response.data.userId}`);
        setTimeout(() => {
          onSuccess(response.data.userId);
        }, 1500);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded">
          {error}
        </div>
      )}
      {success && (
        <div className="bg-green-50 border border-green-200 text-green-700 px-4 py-3 rounded">
          {success}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">
            Service Discovery URL *
          </label>
          <input
            type="url"
            name="serviceDiscoveryUrl"
            value={formData.serviceDiscoveryUrl}
            onChange={handleInputChange}
            placeholder="http://example.com/discover"
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
            required
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">
            Alert Endpoint URL *
          </label>
          <input
            type="url"
            name="alertEndpoint"
            value={formData.alertEndpoint}
            onChange={handleInputChange}
            placeholder="http://example.com/alerts"
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
            required
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">
            Probing Frequency (seconds)
          </label>
          <input
            type="number"
            name="probingFrequency"
            value={formData.probingFrequency}
            onChange={handleInputChange}
            placeholder="60"
            min="1"
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-gray-900 placeholder-gray-400"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">
            Incident Cooldown (seconds)
          </label>
          <input
            type="number"
            name="incidentCooldown"
            value={formData.incidentCooldown}
            onChange={handleInputChange}
            placeholder="300"
            min="0"
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-gray-900 placeholder-gray-400"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">
            Timeout Threshold (seconds)
          </label>
          <input
            type="number"
            name="timeoutThreshold"
            value={formData.timeoutThreshold}
            onChange={handleInputChange}
            placeholder="30"
            min="1"
            max="60"
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-gray-900 placeholder-gray-400"
          />
        </div>
      </div>

      {/* Incident Specifications */}
      <div className="border-t pt-6">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Incident Specifications *</h3>

        {formData.incidentSpecs.length > 0 && (
          <div className="mb-4 space-y-2">
            {formData.incidentSpecs.map((incident, index) => (
              <div key={index} className="flex justify-between items-center bg-gray-50 p-3 rounded">
                <div>
                  <p className="font-medium">{incident.name}</p>
                  <p className="text-sm text-gray-600">
                    Severity: {incident.severity}, Min Instances: {incident.minAffectedInstances}, Sample Size: {incident.sampleSize}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => removeIncident(index)}
                  className="bg-red-600 text-white px-3 py-1 rounded text-sm hover:bg-red-700"
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        )}

        <div className="bg-gray-50 p-4 rounded space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700">
              Incident Name
            </label>
            <input
              type="text"
              name="name"
              value={incidentForm.name}
              onChange={handleIncidentChange}
              placeholder="e.g., High Latency"
              className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Severity</label>
              <input
                type="number"
                name="severity"
                value={incidentForm.severity}
                onChange={handleIncidentChange}
                placeholder="1"
                min="1"
                className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-gray-900 placeholder-gray-400"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700">
                Min Affected Instances
              </label>
              <input
                type="number"
                name="minAffectedInstances"
                value={incidentForm.minAffectedInstances}
                onChange={handleIncidentChange}
                placeholder="1"
                min="1"
                className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-gray-900 placeholder-gray-400"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700">Sample Size (rounds)</label>
              <input
                type="number"
                name="sampleSize"
                value={incidentForm.sampleSize}
                onChange={handleIncidentChange}
                placeholder="5"
                min="1"
                max="100"
                className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-gray-900 placeholder-gray-400"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700">Incident Type</label>
              <select
                name="incidentType"
                value={incidentForm.incidentType}
                onChange={handleIncidentChange}
                className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="latency">Latency</option>
                <option value="bad_codes">Bad codes</option>
                <option value="timeout">Timeout</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-1 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">
                {incidentForm.incidentType === 'latency' ? 'Percentile' : 'Threshold [%]'}
              </label>
              <input
                type="number"
                name="percent"
                value={incidentForm.percent}
                onChange={handleIncidentChange}
                placeholder={incidentForm.incidentType === 'latency' ? '95' : '5'}
                min="0"
                max="100"
                className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-gray-900 placeholder-gray-400"
              />
            </div>
          </div>

          {incidentForm.incidentType === 'latency' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700">
                  Latency Threshold (ms)
                </label>
                <input
                  type="number"
                  name="latencyThreshold"
                  value={incidentForm.latencyThreshold}
                  onChange={handleIncidentChange}
                  placeholder="1000"
                  min="0"
                  className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-gray-900 placeholder-gray-400"
                />
              </div>
            </div>
          )}

          {incidentForm.incidentType === 'bad_codes' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700">
                  Bad Response Codes (CSV)
                </label>
                <input
                  type="text"
                  name="badResponseCodes"
                  value={incidentForm.badResponseCodes}
                  onChange={handleIncidentChange}
                  placeholder="500-599,404"
                  className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-gray-900 placeholder-gray-400"
                />
              </div>
            </div>
          )}

          <button
            type="button"
            onClick={addIncident}
            className="w-full bg-green-600 text-white px-4 py-2 rounded hover:bg-green-700"
          >
            Add Incident
          </button>
        </div>
      </div>

      <button
        type="submit"
        disabled={loading || formData.incidentSpecs.length === 0}
        className="w-full bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 disabled:bg-gray-400"
      >
        {loading ? 'Registering...' : 'Register'}
      </button>

      <button
        type="button"
        onClick={() => {
          setFormData({
            serviceDiscoveryUrl: '',
            alertEndpoint: '',
            probingFrequency: '',
            incidentCooldown: '',
            timeoutThreshold: '',
            incidentSpecs: []
          });
          setIncidentForm({
            name: '',
            severity: '',
            minAffectedInstances: '',
            incidentType: 'latency',
            sampleSize: '',
            percent: '',
            latencyThreshold: '',
            badResponseCodes: ''
          });
          setError('');
          setSuccess('');
        }}
        className="w-full bg-gray-400 text-white px-4 py-2 rounded hover:bg-gray-500"
      >
        Clear Form
      </button>
    </form>
  );
}

export default RegistrationForm;
