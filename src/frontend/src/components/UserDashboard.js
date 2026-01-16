import React, { useState, useEffect } from 'react';
import axios from 'axios';

function UserDashboard({ userId, onUserDeleted }) {
  const [userData, setUserData] = useState(null);
  const [healthStatus, setHealthStatus] = useState({ healthy: true, incidents: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deleting, setDeleting] = useState(false);
  const [roundsToShow, setRoundsToShow] = useState(20);
  const [showColorSettings, setShowColorSettings] = useState(false);
  
  // Customizable latency thresholds (purely visual, stored in localStorage)
  const [colorThresholds, setColorThresholds] = useState(() => {
    const saved = localStorage.getItem('latencyColorThresholds');
    return saved ? JSON.parse(saved) : { good: 200, ok: 500 };
  });

  // Save color thresholds to localStorage whenever they change
  useEffect(() => {
    localStorage.setItem('latencyColorThresholds', JSON.stringify(colorThresholds));
  }, [colorThresholds]);

  useEffect(() => {
    fetchUserData();
    fetchHealthStatus();
    const interval = setInterval(() => {
      fetchUserData();
      fetchHealthStatus();
    }, 1000);
    return () => clearInterval(interval);
  }, [userId]);

  const fetchUserData = async () => {
    try {
      const response = await axios.get(`/api/user/${userId}`);
      setUserData(response.data);
      setError('');
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to load user data');
    } finally {
      setLoading(false);
    }
  };

  const fetchHealthStatus = async () => {
    try {
      const response = await axios.get(`/api/user/${userId}/health`);
      setHealthStatus(response.data);
    } catch (err) {
      // Silently fail for health status to not disrupt main data
      console.error('Failed to fetch health status:', err);
    }
  };

  const handleDeleteUser = async () => {
    if (!window.confirm('Are you sure you want to delete this user? This action cannot be undone.')) {
      return;
    }

    setDeleting(true);
    try {
      await axios.delete(`/api/user/${userId}`);
      if (onUserDeleted) {
        onUserDeleted();
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to delete user');
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="text-gray-600">Loading user data...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded">
        {error}
      </div>
    );
  }

  if (!userData) {
    return (
      <div className="bg-yellow-50 border border-yellow-200 text-yellow-700 px-4 py-3 rounded">
        No user data found
      </div>
    );
  }

  const { user, endpoints, incidents, timeseries } = userData;

  return (
    <div className="space-y-6">
      {/* Health Status Banner */}
      <div className={`rounded-lg shadow p-8 text-center ${
        healthStatus.healthy 
          ? 'bg-green-50 border-2 border-green-500' 
          : 'bg-red-50 border-2 border-red-500'
      }`}>
        {healthStatus.healthy ? (
          <div>
            <h2 className="text-4xl font-bold text-green-700 mb-2">✓ Service Healthy</h2>
            <p className="text-green-600 text-lg">All systems operational</p>
          </div>
        ) : (
          <div>
            <h2 className="text-4xl font-bold text-red-700 mb-2">⚠ Service Unhealthy</h2>
            <p className="text-red-600 text-lg mb-4">Active incidents detected (Severity {healthStatus.incidents[0].severity}):</p>
            <div className="space-y-2">
              {healthStatus.incidents.map((incident, idx) => (
                <div key={idx} className="bg-red-100 rounded p-3 text-red-900 font-semibold">
                  {incident.name}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* User Profile Section */}
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-2xl font-bold text-gray-900 mb-4">User Profile</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <h3 className="text-sm font-medium text-gray-500 uppercase tracking-wide">User ID</h3>
            <p className="mt-2 text-lg font-medium text-gray-900 break-all">{user.user_id}</p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-gray-500 uppercase tracking-wide">
              Service Discovery Endpoint
            </h3>
            <p className="mt-2 text-lg font-medium text-gray-900 break-all">
              {user.service_discovery_endpoint}
            </p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-gray-500 uppercase tracking-wide">
              Alert Endpoint
            </h3>
            <p className="mt-2 text-lg font-medium text-gray-900 break-all">{user.alert_endpoint}</p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-gray-500 uppercase tracking-wide">
              Probing Frequency
            </h3>
            <p className="mt-2 text-lg font-medium text-gray-900">
              {user.probing_frequency_s} seconds
            </p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-gray-500 uppercase tracking-wide">
              Incident Cooldown
            </h3>
            <p className="mt-2 text-lg font-medium text-gray-900">
              {user.incident_cooldown_s} seconds
            </p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-gray-500 uppercase tracking-wide">
              Timeout Threshold
            </h3>
            <p className="mt-2 text-lg font-medium text-gray-900">
              {user.timeout_threshold_s} seconds
            </p>
          </div>
        </div>
        <button
          onClick={handleDeleteUser}
          disabled={deleting}
          className="mt-6 bg-red-600 text-white px-4 py-2 rounded hover:bg-red-700 disabled:bg-gray-400"
        >
          {deleting ? 'Deleting...' : 'Delete User'}
        </button>
      </div>

      {/* Health Endpoints Section */}
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-2xl font-bold text-gray-900 mb-4">Health Endpoints</h2>
        {endpoints && endpoints.length > 0 ? (
          <div className="space-y-2">
            {endpoints.map((endpoint, index) => (
              <div key={index} className="flex items-center p-3 bg-gray-50 rounded">
                <span className="text-green-600 mr-2">✓</span>
                <span className="text-gray-900">{endpoint}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-gray-600">No health endpoints found</p>
        )}
      </div>

      {/* Incident Specifications Section */}
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-2xl font-bold text-gray-900 mb-4">Incident Specifications</h2>
        {incidents && incidents.length > 0 ? (
          <div className="space-y-4">
            {incidents.map((incident, index) => (
              <div key={index} className="border border-gray-200 rounded p-4">
                <h3 className="font-bold text-gray-900">{incident.name}</h3>
                <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mt-2 text-sm">
                  <div>
                    <span className="text-gray-600">Severity:</span>
                    <span className="ml-2 font-medium">{incident.severity}</span>
                  </div>
                  <div>
                    <span className="text-gray-600">Min Instances:</span>
                    <span className="ml-2 font-medium">{incident.min_affected_instances}</span>
                  </div>
                  <div>
                    <span className="text-gray-600">Type:</span>
                    <span className="ml-2 font-medium">{incident.incident_type}</span>
                  </div>
                  <div>
                    <span className="text-gray-600">Sample Size:</span>
                    <span className="ml-2 font-medium">{incident.sample_size} rounds</span>
                  </div>
                  <div>
                    <span className="text-gray-600">{incident.incident_type === 'latency' ? 'Percentile' : 'Threshold [%]'}:</span>
                    <span className="ml-2 font-medium">{incident.percent}</span>
                  </div>
                  {incident.latency_threshold_ms && (
                    <div>
                      <span className="text-gray-600">Latency Threshold:</span>
                      <span className="ml-2 font-medium">{incident.latency_threshold_ms}ms</span>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-gray-600">No incident specifications found</p>
        )}
      </div>

      {/* TimeSeries Data Grid */}
      <div className="bg-white rounded-lg shadow p-6">
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-2xl font-bold text-gray-900">Recent Probe Data</h2>
          <div className="flex items-center gap-4">
            <button
              onClick={() => setShowColorSettings(!showColorSettings)}
              className="text-sm text-blue-600 hover:text-blue-800 underline"
            >
              {showColorSettings ? 'Hide' : 'Show'} Color Settings
            </button>
            <div className="flex items-center gap-2">
              <label htmlFor="roundsSelect" className="text-sm font-medium text-gray-700">
                Show rounds:
              </label>
              <select
                id="roundsSelect"
                value={roundsToShow}
                onChange={(e) => setRoundsToShow(Number(e.target.value))}
                className="border border-gray-300 rounded px-3 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value={10}>10</option>
                <option value={20}>20</option>
                <option value={30}>30</option>
                <option value={50}>50</option>
              </select>
            </div>
          </div>
        </div>

        {/* Color Settings Panel */}
        {showColorSettings && (
          <div className="mb-4 p-4 bg-blue-50 border border-blue-200 rounded">
            <h3 className="text-sm font-medium text-gray-700 mb-3">Customize Latency Color Thresholds (Visual Only)</h3>
            <p className="text-xs text-gray-600 mb-3">These settings only affect the grid colors and do not impact the alerting platform.</p>
            <div className="flex gap-4">
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">
                  Good threshold (ms)
                </label>
                <input
                  type="number"
                  value={colorThresholds.good}
                  onChange={(e) => setColorThresholds(prev => ({ ...prev, good: Number(e.target.value) }))}
                  min="1"
                  className="border border-gray-300 rounded px-2 py-1 text-sm w-24"
                />
                <p className="text-xs text-gray-500 mt-1">&lt; {colorThresholds.good}ms = Green</p>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">
                  OK threshold (ms)
                </label>
                <input
                  type="number"
                  value={colorThresholds.ok}
                  onChange={(e) => setColorThresholds(prev => ({ ...prev, ok: Number(e.target.value) }))}
                  min={colorThresholds.good + 1}
                  className="border border-gray-300 rounded px-2 py-1 text-sm w-24"
                />
                <p className="text-xs text-gray-500 mt-1">{colorThresholds.good}-{colorThresholds.ok}ms = Light Green</p>
              </div>
              <div className="flex items-end">
                <button
                  onClick={() => setColorThresholds({ good: 200, ok: 500 })}
                  className="text-xs text-blue-600 hover:text-blue-800 underline mb-1"
                >
                  Reset to defaults
                </button>
              </div>
            </div>
          </div>
        )}
        
        {/* Color Legend */}
        <div className="mb-4 p-3 bg-gray-50 rounded">
          <p className="text-sm font-medium text-gray-700 mb-2">Color Legend:</p>
          <div className="flex flex-wrap gap-3 text-xs">
            <div className="flex items-center">
              <div className="w-8 h-6 bg-gray-400 border border-gray-500 mr-1"></div>
              <span>N/A (no data)</span>
            </div>
            <div className="flex items-center">
              <div className="w-8 h-6 bg-red-500 border border-red-600 mr-1"></div>
              <span>TLE (timeout)</span>
            </div>
            <div className="flex items-center">
              <div className="w-8 h-6 bg-purple-500 border border-purple-600 mr-1"></div>
              <span>Bad code (4xx/5xx)</span>
            </div>
            <div className="flex items-center">
              <div className="w-8 h-6 bg-green-500 border border-green-600 mr-1"></div>
              <span>Good (&lt;{colorThresholds.good}ms)</span>
            </div>
            <div className="flex items-center">
              <div className="w-8 h-6 bg-green-300 border border-green-400 mr-1"></div>
              <span>OK ({colorThresholds.good}-{colorThresholds.ok}ms)</span>
            </div>
            <div className="flex items-center">
              <div className="w-8 h-6 bg-yellow-400 border border-yellow-500 mr-1"></div>
              <span>Slow (&gt;{colorThresholds.ok}ms)</span>
            </div>
          </div>
        </div>

        {timeseries && timeseries.length > 0 && endpoints && endpoints.length > 0 ? (
          <div className="overflow-x-auto">
            {(() => {
              // Get all unique rounds and sort descending (to get most recent)
              const allRounds = [...new Set(timeseries.map(t => t.round_id))].sort((a, b) => b - a);
              const recentRounds = allRounds.slice(0, roundsToShow).reverse(); // Reverse so oldest is on left, newest on right
              
              // Create a lookup map: endpoint -> round -> data
              const dataMap = {};
              endpoints.forEach(ep => {
                dataMap[ep] = {};
              });
              
              timeseries.forEach(t => {
                if (dataMap[t.endpoint_url]) {
                  dataMap[t.endpoint_url][t.round_id] = t;
                }
              });

              // Helper to get cell color
              const getCellColor = (data) => {
                if (!data) return 'bg-gray-400 text-gray-900'; // N/A
                if (data.timeout) return 'bg-red-500 text-white'; // Timeout
                
                const code = data.response_code;
                if (code && (code >= 400)) return 'bg-purple-500 text-white'; // Bad code
                
                const latency = data.latency_ms;
                if (latency < colorThresholds.good) return 'bg-green-500 text-white';
                if (latency < colorThresholds.ok) return 'bg-green-300 text-gray-900';
                return 'bg-yellow-400 text-gray-900';
              };

              const getCellText = (data) => {
                if (!data) return 'N/A';
                if (data.timeout) return 'TLE';
                if (data.response_code && data.response_code >= 400) return data.response_code;
                return data.latency_ms;
              };

              // Calculate time offsets for each round
              const mostRecentRound = recentRounds[recentRounds.length - 1];
              const probingFrequency = user.probing_frequency_s || 10;

              const formatTimeOffset = (seconds) => {
                if (seconds === 0) return 'now';
                const absSeconds = Math.abs(seconds);
                if (absSeconds < 60) return `${seconds}s`;
                const minutes = Math.floor(absSeconds / 60);
                const remainingSeconds = absSeconds % 60;
                return remainingSeconds > 0 
                  ? `${seconds < 0 ? '-' : ''}${minutes}m${remainingSeconds}s`
                  : `${seconds < 0 ? '-' : ''}${minutes}m`;
              };

              return (
                <table className="min-w-full border-collapse">
                  <thead>
                    <tr>
                      <th className="sticky left-0 bg-gray-50 border border-gray-300 px-4 py-2 text-left text-xs font-medium text-gray-700">
                        Endpoint
                      </th>
                      {recentRounds.map(round => {
                        const timeOffset = (round - mostRecentRound) * probingFrequency;
                        return (
                          <th key={round} className="border border-gray-300 px-2 py-2 text-xs font-medium text-gray-700">
                            {formatTimeOffset(timeOffset)}
                          </th>
                        );
                      })}
                    </tr>
                  </thead>
                  <tbody>
                    {endpoints.map((endpoint, idx) => (
                      <tr key={idx}>
                        <td className="sticky left-0 bg-gray-50 border border-gray-300 px-4 py-2 text-sm font-medium text-gray-900 max-w-xs truncate">
                          {endpoint}
                        </td>
                        {recentRounds.map(round => {
                          const data = dataMap[endpoint][round];
                          return (
                            <td 
                              key={round} 
                              className={`border border-gray-300 px-2 py-2 text-center text-xs font-mono ${getCellColor(data)}`}
                              title={data ? `Round ${round}: ${data.timeout ? 'Timeout' : `${data.latency_ms}ms (${data.response_code || 'N/A'})`}` : 'No data'}
                            >
                              {getCellText(data)}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              );
            })()}
          </div>
        ) : (
          <p className="text-gray-600">No probe data available yet</p>
        )}
      </div>
    </div>
  );
}

export default UserDashboard;
