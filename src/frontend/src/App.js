import React, { useState } from 'react';
import axios from 'axios';
import './App.css';
import RegistrationForm from './components/RegistrationForm';
import UserDashboard from './components/UserDashboard';

function App() {
  const [userId, setUserId] = useState(null);
  const [activeTab, setActiveTab] = useState('register');

  const handleRegistrationSuccess = (newUserId) => {
    setUserId(newUserId);
    setActiveTab('dashboard');
  };

  const handleLogout = () => {
    setUserId(null);
    setActiveTab('register');
  };

  return (
    <div className="App min-h-screen bg-gray-100">
      <header className="bg-blue-600 text-white shadow">
        <div className="max-w-7xl mx-auto px-4 py-6">
          <h1 className="text-3xl font-bold">Alerting Platform</h1>
          <p className="text-blue-200 mt-2">Monitor your services and get instant alerts</p>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-8">
        {!userId ? (
          <div className="bg-white rounded-lg shadow p-6">
            <div className="mb-4 border-b border-gray-200">
              <button
                onClick={() => setActiveTab('register')}
                className={`py-2 px-4 font-medium ${
                  activeTab === 'register'
                    ? 'border-b-2 border-blue-600 text-blue-600'
                    : 'text-gray-600 hover:text-gray-900'
                }`}
              >
                Register New User
              </button>
              <button
                onClick={() => setActiveTab('query')}
                className={`py-2 px-4 font-medium ${
                  activeTab === 'query'
                    ? 'border-b-2 border-blue-600 text-blue-600'
                    : 'text-gray-600 hover:text-gray-900'
                }`}
              >
                View User
              </button>
            </div>

            {activeTab === 'register' && (
              <RegistrationForm onSuccess={handleRegistrationSuccess} />
            )}

            {activeTab === 'query' && (
              <UserQueryForm onUserSelected={setUserId} />
            )}
          </div>
        ) : (
          <div>
            <button
              onClick={handleLogout}
              className="mb-4 bg-red-600 text-white px-4 py-2 rounded hover:bg-red-700"
            >
              Logout
            </button>
            <UserDashboard userId={userId} onUserDeleted={handleLogout} />
          </div>
        )}
      </main>
    </div>
  );
}

function UserQueryForm({ onUserSelected }) {
  const [userId, setUserId] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const response = await axios.get(`/api/user/${userId}`);
      if (response.status === 200) {
        onUserSelected(userId);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'User not found');
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-gray-700">User ID</label>
        <input
          type="text"
          value={userId}
          onChange={(e) => setUserId(e.target.value)}
          placeholder="Enter your user ID"
          className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
          required
        />
      </div>
      {error && <div className="text-red-600 text-sm">{error}</div>}
      <button
        type="submit"
        disabled={loading}
        className="w-full bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 disabled:bg-gray-400"
      >
        {loading ? 'Loading...' : 'View User'}
      </button>
    </form>
  );
}

export default App;
