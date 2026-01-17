
# Generate all relevant rounds in descending order given:
# - `incidents` - list of user's incidents,
# - `last_round` - most recent round ID,
# - `probing_freq_s` - user's probing frequency.
def gen_relevant_rounds(incidents, last_round, probing_freq_s):
    # Calculate the first relevant round
    max_lookback = max([incident['sample_size'] for incident in incidents])
    last_concerning_round = (last_round // probing_freq_s) * probing_freq_s
    first_round = max(0, last_concerning_round - (max_lookback - 1) * probing_freq_s)

    # Get all relevant rounds in descending order
    return list(reversed([first_round + r * probing_freq_s for r in range(0, max_lookback)]))

# Check if the provided data satisfies the given incident specs.
def is_triggered(incident, sample_data, relevant_rounds, last_round):

    if incident['incident_type'] == 'latency':
        # Collect latency data
        latencies = [d['latency_ms'] for d in sample_data]

        # Add missing data points as in-progress
        for r in relevant_rounds:
            if r not in [d['round_id'] for d in sample_data]:
                so_far_latency_ms = (last_round - r) * 1000
                latencies.append(so_far_latency_ms)

        # Check latency percentile across sample
        latencies = sorted(latencies)
        
        percentile_index = int((incident['percent'] / 100.0) * len(latencies)) - 1
        percentile_index = max(0, percentile_index)
        percentile_value = latencies[percentile_index]
        if percentile_value > incident['latency_threshold_ms']:
            return True

    elif incident['incident_type'] == 'bad_codes':
        # Check bad response codes percentage across sample
        # Note: -1 is always treated as a bad code (connection/DNS errors)
        bad_codes = [int(c.strip()) for c in incident['bad_response_codes'].split(',')] if incident['bad_response_codes'] else []
        bad_count = sum(1 for d in sample_data if not d['timeout'] and (d['response_code'] in bad_codes or d['response_code'] == -1))
        total_count = len(relevant_rounds)
        print(f'bad_codes: {bad_codes}, bad_count: {bad_count}, total_count: {total_count}, incident_percent: {incident['percent']}')
        
        if total_count > 0:
            bad_percent = (bad_count / total_count) * 100
            if bad_percent >= incident['percent']:
                return True

    elif incident['incident_type'] == 'timeout':
        # Check timeout percentage across sample
        timeout_count = sum(1 for d in sample_data if d['timeout'])
        total_count = len(relevant_rounds)
        
        if total_count > 0:
            timeout_percent = (timeout_count / total_count) * 100
            if timeout_percent >= incident['percent']:
                return True
    
    return False

# Detect all incidents from the given data.
def detect_incidents(endpoints, incidents, timeseries, all_rounds, last_round):
    if not timeseries:
        return []
    
    triggered_incidents = []
    
    # Check each incident specification
    for incident in incidents:
        # Get the last N rounds based on sample_size
        sample_size = incident['sample_size']
        relevant_rounds = all_rounds[:sample_size]

        # Get data on each monitored endpoint
        triggered_endpoints = 0
        for endpoint in endpoints:
            sample_data = [ts for ts in timeseries if ts['round_id'] in relevant_rounds and ts['endpoint_url'] == endpoint['endpoint_url']]
            if is_triggered(incident, sample_data, relevant_rounds, last_round):
                triggered_endpoints += 1
        
        if triggered_endpoints >= incident['min_affected_instances']:
            triggered_incidents.append(dict(incident))
    
    return triggered_incidents