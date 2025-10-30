#!/usr/bin/env python3
import signal
import sys
import time
import threading
import os
from flask import Flask, render_template_string, jsonify
from datetime import datetime

app = Flask(__name__)

# Application state
state = {
    'status': 'operational',
    'buffers': [],
    'start_time': datetime.now(),
    'shutdown_initiated': None,
    'shutdown_in_progress': False
}

state_lock = threading.Lock()
shutdown_event = threading.Event()

# [Same HTML_TEMPLATE as before]
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>HelloWorld App Status</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 800px;
            margin: 50px auto;
            padding: 20px;
            background: #f5f5f5;
        }
        .status-box {
            padding: 30px;
            border-radius: 10px;
            text-align: center;
            margin: 20px 0;
            font-size: 24px;
            font-weight: bold;
        }
        .operational { background: #4CAF50; color: white; }
        .buffers-dirty { background: #FF9800; color: white; }
        .draining { background: #2196F3; color: white; }
        .buffers-clean { background: #9C27B0; color: white; }
        .terminating { background: #F44336; color: white; }
        
        .info {
            background: white;
            padding: 20px;
            border-radius: 5px;
            margin: 10px 0;
        }
        .buffer-list {
            max-height: 200px;
            overflow-y: auto;
            background: #eee;
            padding: 10px;
            border-radius: 5px;
        }
        .request-status {
            padding: 10px;
            margin: 10px 0;
            border-radius: 5px;
        }
        .accepting { background: #4CAF50; color: white; }
        .rejecting { background: #F44336; color: white; }
    </style>
    <script>
        function updateStatus() {
            fetch('/status')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('status').className = 'status-box ' + data.status.replace(' ', '-');
                    document.getElementById('status').textContent = data.status.toUpperCase();
                    document.getElementById('uptime').textContent = data.uptime;
                    document.getElementById('buffer-count').textContent = data.buffer_count;
                    document.getElementById('buffer-list').textContent = data.buffers.join('\\n');
                    document.getElementById('request-status').textContent = data.accepting_requests ? 'ACCEPTING REQUESTS' : 'REJECTING REQUESTS';
                    document.getElementById('request-status').className = 'request-status ' + (data.accepting_requests ? 'accepting' : 'rejecting');
                    
                    if (data.shutdown_time) {
                        document.getElementById('shutdown-info').style.display = 'block';
                        document.getElementById('shutdown-time').textContent = data.shutdown_time;
                    }
                })
                .catch(err => {
                    console.error('Status update failed:', err);
                });
        }
        
        function testRequest() {
            fetch('/hello')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('test-result').textContent = JSON.stringify(data, null, 2);
                    document.getElementById('test-result').style.color = 'green';
                })
                .catch(err => {
                    document.getElementById('test-result').textContent = 'Request failed: ' + err;
                    document.getElementById('test-result').style.color = 'red';
                });
        }
        
        setInterval(updateStatus, 500);
        updateStatus();
    </script>
</head>
<body>
    <h1>🌍 HelloWorld Application</h1>
    
    <div id="status" class="status-box operational">OPERATIONAL</div>
    
    <div id="request-status" class="request-status accepting">ACCEPTING REQUESTS</div>
    
    <div class="info">
        <strong>Uptime:</strong> <span id="uptime">0s</span><br>
        <strong>Active Buffers:</strong> <span id="buffer-count">0</span><br>
        <button onclick="testRequest()">Test /hello Request</button>
        <pre id="test-result" style="margin-top: 10px;"></pre>
    </div>
    
    <div class="info" id="shutdown-info" style="display: none;">
        <strong>⚠️ Shutdown Initiated:</strong> <span id="shutdown-time"></span>
    </div>
    
    <div class="info">
        <strong>Buffer Contents:</strong>
        <pre class="buffer-list" id="buffer-list"></pre>
    </div>
    
    <div class="info">
        <h3>Shutdown Lifecycle:</h3>
        <ol>
            <li><strong>operational</strong> - Normal operation, accepting requests</li>
            <li><strong>buffers dirty</strong> - Shutdown requested, buffers have data (still serving status)</li>
            <li><strong>draining</strong> - Flushing buffers (still serving status)</li>
            <li><strong>buffers clean</strong> - All buffers flushed (still serving status)</li>
            <li><strong>terminating</strong> - Final cleanup, about to exit</li>
            <li><strong>Killed</strong> - Process terminated (check logs)</li>
        </ol>
        <p><strong>Note:</strong> UI remains responsive during shutdown! Only /hello requests are rejected.</p>
    </div>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/status')
def status():
    """Status endpoint - always available"""
    with state_lock:
        uptime = (datetime.now() - state['start_time']).total_seconds()
        return jsonify({
            'status': state['status'],
            'uptime': f"{uptime:.1f}s",
            'buffer_count': len(state['buffers']),
            'buffers': state['buffers'],
            'accepting_requests': state['status'] == 'operational',
            'shutdown_time': state['shutdown_initiated'].strftime('%H:%M:%S') if state['shutdown_initiated'] else None
        })

@app.route('/health')
def health():
    """Kubernetes probes use this endpoint; returns 503 when shutting down."""
    with state_lock:
        if state['status'] == 'operational':
            return jsonify({'status': 'ok'}), 200
        return jsonify({'status': state['status']}), 503

@app.route('/hello')
def hello():
    """Business endpoint - rejected during shutdown"""
    with state_lock:
        if state['status'] == 'operational':
            current_time = datetime.now()
            uptime_seconds = (current_time - state['start_time']).total_seconds()
            uptime_str = f"{uptime_seconds:.1f}s"
            pod_name = os.environ.get('HOSTNAME', 'unknown')
            msg = f"Hello at {current_time.strftime('%H:%M:%S.%f')[:-3]} (uptime: {uptime_str}, pod: {pod_name})"
            state['buffers'].append(msg)
            state['buffers'] = state['buffers'][-10:]
            print(f"{datetime.now()} - ✅ Served /hello request from pod {pod_name}")
            return jsonify({
                'message': msg, 
                'buffer_size': len(state['buffers']),
                'uptime': uptime_str,
                'pod_name': pod_name,
                'timestamp': current_time.isoformat()
            })
        else:
            print(f"{datetime.now()} - ❌ Rejected /hello request (status: {state['status']})")
            return jsonify({'error': 'Service shutting down', 'status': state['status']}), 503

def simulate_work():
    """Background thread simulating ongoing work"""
    print(f"{datetime.now()} - Background worker started")
    while state['status'] == 'operational':
        time.sleep(2)
        with state_lock:
            if state['status'] == 'operational':
                msg = f"Auto-generated data at {datetime.now().strftime('%H:%M:%S')}"
                state['buffers'].append(msg)
                state['buffers'] = state['buffers'][-10:]
    print(f"{datetime.now()} - Background worker stopped")

def shutdown_sequence():
    """Run shutdown in background thread so Flask can still serve /status"""
    print(f"\n{'='*60}")
    print(f"{datetime.now()} - 🛑 Shutdown sequence started")
    print(f"{'='*60}")
    
    with state_lock:
        state['shutdown_initiated'] = datetime.now()
        state['status'] = 'buffers dirty'
    
    print(f"{datetime.now()} - Status: BUFFERS DIRTY")
    print(f"{datetime.now()} - Current buffer count: {len(state['buffers'])}")
    print(f"{datetime.now()} - ✅ HTTP /status endpoint still responsive!")
    time.sleep(2)
    
    # Draining phase
    with state_lock:
        state['status'] = 'draining'
    print(f"{datetime.now()} - Status: DRAINING")
    print(f"{datetime.now()} - Flushing {len(state['buffers'])} buffer entries...")
    print(f"{datetime.now()} - ✅ HTTP /status endpoint still responsive!")
    
    # Simulate flushing buffers
    with state_lock:
        buffer_count = len(state['buffers'])
        for i, buffer_item in enumerate(state['buffers'], 1):
            print(f"{datetime.now()} -   Flushing [{i}/{buffer_count}]: {buffer_item}")
            time.sleep(0.3)
        state['buffers'].clear()
    
    time.sleep(1)
    
    # Buffers clean
    with state_lock:
        state['status'] = 'buffers clean'
    print(f"{datetime.now()} - Status: BUFFERS CLEAN")
    print(f"{datetime.now()} - All buffers flushed successfully")
    print(f"{datetime.now()} - ✅ HTTP /status endpoint still responsive!")
    time.sleep(2)
    
    # Terminating
    with state_lock:
        state['status'] = 'terminating'
    print(f"{datetime.now()} - Status: TERMINATING")
    print(f"{datetime.now()} - Performing final cleanup...")
    time.sleep(1)
    
    print(f"{datetime.now()} - Closing connections...")
    time.sleep(0.5)
    
    print(f"{'='*60}")
    print(f"{datetime.now()} - ☠️  KILLED")
    print(f"{'='*60}\n")
    
    # Exit the process
    sys.exit(0)

def graceful_shutdown(signum, frame):
    """Signal handler - just triggers shutdown thread"""
    with state_lock:
        if state['shutdown_in_progress']:
            print(f"{datetime.now()} - Shutdown already in progress, ignoring signal")
            return
        state['shutdown_in_progress'] = True
    
    print(f"{datetime.now()} - 📨 Received SIGTERM (signal {signum})")
    print(f"{datetime.now()} - Starting shutdown in background thread...")
    
    # Run shutdown in separate thread so Flask can continue serving
    shutdown_thread = threading.Thread(target=shutdown_sequence, daemon=False)
    shutdown_thread.start()

if __name__ == '__main__':
    # Register signal handler
    signal.signal(signal.SIGTERM, graceful_shutdown)
    signal.signal(signal.SIGINT, graceful_shutdown)
    
    print(f"{datetime.now()} - 🚀 HelloWorld application starting...")
    print(f"{datetime.now()} - Status: OPERATIONAL")
    
    # Start background worker
    worker_thread = threading.Thread(target=simulate_work, daemon=True)
    worker_thread.start()
    
    # Start Flask app
    app.run(host='0.0.0.0', port=8080, debug=False, threaded=True)
