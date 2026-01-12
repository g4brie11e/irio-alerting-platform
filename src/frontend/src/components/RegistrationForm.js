import React, { useState } from 'react';
import axios from 'axios';

function RegistrationForm({ onSuccess }) {
  const [formData, setFormData] = useState({
    serviceDiscoveryUrl: '',
    alertEndpoint: '',
    probingFrequency: 60,
    incidentCooldown: 300,
    timeoutThreshold: 30,
    incidentSpecs: []
  });

  const [incidentForm, setIncidentForm] = useState({
    name: '',
    severity: 1,
    minAffectedInstances: 1,
    incidentType: 'latency',
    sampleSize: 5,
    percent: 95,
    latencyThreshold: 1000,
    badResponseCodes: '500,502,503'
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: isNaN(value) ? value : Number(value)
    }));
  };

  const handleIncidentChange = (e) => {
    const { name, value } = e.target;
    setIncidentForm(prev => ({
      ...prev,
      [name]: isNaN(value) ? value : Number(value)
    }));
  };

  const addIncident = () => {
    if (!incidentForm.name) {
      setError('Incident name is required');
      return;
    }
    setFormData(prev => ({
      ...prev,
      incidentSpecs: [...prev.incidentSpecs, { ...incidentForm }]
    }));
    setIncidentForm({
      name: '',
      severity: 1,
      minAffectedInstances: 1,
      incidentType: 'latency',
      sampleSize: 5,
      percent: 95,
      latencyThreshold: 1000,
      badResponseCodes: '500,502,503'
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
      const response = await axios.post('/api/register', formData);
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
            min="1"
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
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
            min="0"
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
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
                min="1"
                className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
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
                min="1"
                className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700">Sample Size (rounds)</label>
              <input
                type="number"
                name="sampleSize"
                value={incidentForm.sampleSize}
                onChange={handleIncidentChange}
                min="1"
                max="100"
                className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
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
                min="0"
                max="100"
                className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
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
                  min="0"
                  className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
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
                  placeholder="500,502,503"
                  className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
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
    </form>
  );
}

export default RegistrationForm;
