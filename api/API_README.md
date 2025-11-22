# Stake Manager API

Flask REST API for the DynamicStakeManager with configuration support.

## 🚀 Quick Start

### 1. Start the API Server

```bash
# From project root
python3 api/stake_manager_api.py --config tests/scripts_v2/stake_config.yaml --port 5001
```

### 2. Start the React Frontend

```bash
# In another terminal
cd react_ui
npm start
```

### 3. Access the Application

- **Frontend**: http://localhost:3000
- **API**: http://localhost:5001
- **Stake Manager**: Click "🎯 Stake Manager" button in the app

## 📡 API Endpoints

### Health Check

```bash
GET /api/health
```

**Response:**
```json
{
  "status": "healthy",
  "manager_initialized": true
}
```

### Get Validators

```bash
GET /api/config/validators
```

**Response:**
```json
{
  "success": true,
  "validators": {
    "119": {
      "hotkey": "5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119",
      "name": "Akihabara Validator",
      "weight": 1.0
    }
  },
  "wallet": {
    "name": "STSCryptoVid",
    "hotkey": "TestHotKey"
  }
}
```

### Get Subnet Configuration

```bash
GET /api/config/subnet/119
```

**Response:**
```json
{
  "success": true,
  "netuid": 119,
  "validator": "5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119",
  "settings": {
    "tolerance": 0.15,
    "min_tolerance": 0.02,
    "max_iterations": 5,
    "adaptive": true
  }
}
```

### Get Wallet Balance

```bash
GET /api/wallet/balance
```

**Response:**
```json
{
  "success": true,
  "balance": 0.580,
  "wallet_name": "STSCryptoVid"
}
```

### Get Stake Info

```bash
POST /api/stake/info
Content-Type: application/json

{
  "netuid": 119,
  "validator_hotkey": "VALIDATOR_HOTKEY"  // optional
}
```

**Response:**
```json
{
  "success": true,
  "netuid": 119,
  "alpha_staked": 1234.5678,
  "tao_equivalent": 0.5,
  "rate": 2469.14,
  "validator_hotkey": "5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119"
}
```

### Stake TAO

```bash
POST /api/stake
Content-Type: application/json

{
  "netuid": 119,
  "target_tao": 0.30,
  "validator_hotkey": "VALIDATOR_HOTKEY",  // optional - uses config
  "adaptive": true,
  "tolerance": 0.10  // optional
}
```

**Response:**
```json
{
  "success": true,
  "operation": "stake",
  "netuid": 119,
  "target_amount": 0.30,
  "actual_amount": 0.295,
  "iterations": 3,
  "final_tolerance": 0.05,
  "validator_hotkey": "5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119",
  "execution_time": 12.45,
  "details": {
    "fill_percentage": 98.3
  }
}
```

### Unstake TAO

```bash
POST /api/unstake
Content-Type: application/json

{
  "netuid": 119,
  "target_tao": 0.10,
  "validator_hotkey": "VALIDATOR_HOTKEY",  // optional - uses config
  "adaptive": true,
  "tolerance": 0.10  // optional
}
```

**Response:**
```json
{
  "success": true,
  "operation": "unstake",
  "netuid": 119,
  "target_amount": 0.10,
  "actual_amount": 0.098,
  "iterations": 2,
  "final_tolerance": 0.03,
  "validator_hotkey": "5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119",
  "execution_time": 8.23,
  "details": {
    "fill_percentage": 98.0
  }
}
```

### Rebalance

```bash
POST /api/rebalance
Content-Type: application/json

{
  "netuid": 119,
  "from_validator": "VALIDATOR_A",
  "to_validator": "VALIDATOR_B",
  "amount_tao": 0.50
}
```

**Response:**
```json
{
  "success": true,
  "unstake": {
    "success": true,
    "actual_amount": 0.495,
    "iterations": 2,
    "error": null
  },
  "stake": {
    "success": true,
    "actual_amount": 0.490,
    "iterations": 3,
    "error": null
  }
}
```

## 🎨 Frontend Features

### Stake Manager UI

- **Tabbed Interface**: Switch between Stake and Unstake operations
- **Wallet Info**: Display wallet name and current balance
- **Configured Validators**: Shows all validators from config file
- **Auto-Fill**: Automatically fills validator hotkey based on subnet
- **Adaptive Tolerance**: Toggle adaptive tolerance adjustment
- **Custom Tolerance**: Set custom tolerance values
- **Real-time Results**: Displays detailed operation results
- **Responsive Design**: Works on desktop and mobile

### Form Fields

1. **Subnet ID** (required)
   - Automatically shows configured validator if available
   
2. **Amount (TAO)** (required)
   - Minimum: 0.01 TAO
   - Step: 0.01
   
3. **Validator Hotkey** (optional)
   - Leave empty to use configured validator
   - Override with custom hotkey if needed
   
4. **Tolerance** (optional)
   - Default: 0.10 (10%)
   - Range: 0.01 - 0.50
   
5. **Adaptive Tolerance** (checkbox)
   - Automatically adjusts tolerance for optimal fills

### Result Display

Shows comprehensive operation details:
- ✅/❌ Success/Failure status
- Operation type (stake/unstake)
- Subnet ID
- Target vs Actual amounts
- Number of iterations
- Final tolerance used
- Execution time
- Validator hotkey
- Fill percentage

## 🔧 Configuration

### API Configuration

```bash
# Start with custom config
python3 api/stake_manager_api.py \
    --config /path/to/config.yaml \
    --host 0.0.0.0 \
    --port 5001 \
    --debug
```

### Frontend Configuration

Edit `StakeManager.js` to change API URL:

```javascript
const API_BASE_URL = 'http://localhost:5001/api';
```

### CORS

CORS is enabled by default for React development. For production:

```python
# In stake_manager_api.py
CORS(app, origins=['https://your-domain.com'])
```

## 🔐 Security

### Environment Variables

```bash
export BTCLI_PASSWORD='your_password'
```

### Dry Run Mode

For testing, enable dry run mode:

```python
# In stake_manager_api.py
manager = DynamicStakeManager(
    config_file=config_path,
    dry_run=True,  # Enable for testing
    verbose=True
)
```

## 📊 Testing

### Test API Endpoints

```bash
# Health check
curl http://localhost:5001/api/health

# Get validators
curl http://localhost:5001/api/config/validators

# Get balance
curl http://localhost:5001/api/wallet/balance

# Stake (dry run)
curl -X POST http://localhost:5001/api/stake \
  -H "Content-Type: application/json" \
  -d '{
    "netuid": 119,
    "target_tao": 0.30,
    "adaptive": true
  }'
```

### Frontend Testing

1. Start API server
2. Start React app
3. Click "🎯 Stake Manager" button
4. Fill form and submit
5. Check console for API calls

## 🐛 Troubleshooting

### API Not Starting

```bash
# Check if port is in use
lsof -i :5001

# Use different port
python3 api/stake_manager_api.py --port 5002
```

### CORS Errors

```bash
# Install flask-cors
pip install flask-cors
```

### Config Not Loading

```bash
# Check config file path
ls -la tests/scripts_v2/stake_config.yaml

# Use absolute path
python3 api/stake_manager_api.py --config /full/path/to/config.yaml
```

### Frontend Not Connecting

1. Check API is running: `curl http://localhost:5001/api/health`
2. Check CORS is enabled
3. Check API_BASE_URL in StakeManager.js
4. Check browser console for errors

## 📝 Example Usage

### Complete Workflow

```bash
# Terminal 1: Start API
cd /path/to/pythonSubTensor
export BTCLI_PASSWORD='your_password'
python3 api/stake_manager_api.py --config tests/scripts_v2/stake_config.yaml

# Terminal 2: Start Frontend
cd react_ui
npm start

# Browser: http://localhost:3000
# Click "🎯 Stake Manager"
# Fill form and stake!
```

## 🚀 Production Deployment

### API Server

```bash
# Use gunicorn for production
pip install gunicorn

gunicorn -w 4 -b 0.0.0.0:5001 api.stake_manager_api:app
```

### Frontend

```bash
# Build for production
cd react_ui
npm run build

# Serve with nginx or similar
```

## 📚 Additional Resources

- [DynamicStakeManager Documentation](../tests/scripts_v2/DYNAMIC_MANAGER_README.md)
- [Configuration System](../tests/scripts_v2/CONFIG_README.md)
- [Stake Config YAML](../tests/scripts_v2/stake_config.yaml)

---

**Built with Flask, React, and the DynamicStakeManager system!**
