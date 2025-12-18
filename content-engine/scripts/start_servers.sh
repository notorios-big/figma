#!/bin/bash
# Start all MCP servers for Figma Carousel Engine

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}Starting Figma Carousel Engine MCP Servers${NC}"
echo "============================================"

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

# Check if venv exists
if [ ! -d ".venv" ]; then
    echo -e "${RED}Virtual environment not found. Please run: python -m venv .venv && pip install -e .${NC}"
    exit 1
fi

# Activate venv
source .venv/bin/activate

# Function to start server in background
start_server() {
    local name=$1
    local module=$2
    local port=$3

    echo -e "${YELLOW}Starting $name on port $port...${NC}"
    python -m $module --port $port &
    echo $! > "/tmp/carousel_${name}.pid"
    sleep 1
}

# Start all servers
start_server "brand_server" "mcp_servers.brand_server.server" 7331
start_server "compliance_server" "mcp_servers.compliance_server.server" 7332
start_server "performance_server" "mcp_servers.performance_server.server" 7333
start_server "research_server" "mcp_servers.research_server.server" 7334
start_server "figma_bridge" "mcp_servers.figma_bridge_server.server" 7337

echo ""
echo -e "${GREEN}All servers started!${NC}"
echo ""
echo "Server URLs:"
echo "  Brand Server:      http://127.0.0.1:7331"
echo "  Compliance Server: http://127.0.0.1:7332"
echo "  Performance Server: http://127.0.0.1:7333"
echo "  Research Server:   http://127.0.0.1:7334"
echo "  Figma Bridge:      http://127.0.0.1:7337"
echo ""
echo "Press Ctrl+C to stop all servers"

# Wait for interrupt
trap "echo 'Stopping servers...'; pkill -f 'mcp_servers'; exit 0" SIGINT SIGTERM

# Keep script running
wait
