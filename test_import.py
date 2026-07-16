#!/usr/bin/env python
"""Quick test to verify app works clean."""

import sys
import warnings

# Suppress warnings
warnings.filterwarnings("ignore")

try:
    from fitnesssupportagent import build_demo_graph, create_default_state, run_agent_turn
    print("✅ All imports successful")
    
    # Quick test
    g = build_demo_graph()
    s = create_default_state()
    print("✅ Graph built and state created")
    
    # Quick turn
    out = run_agent_turn(g, s, "I have a TrailRunner 2000")
    print("✅ Agent turn executed successfully")
    print(f"   Response: {out['assistant_message'][:50]}...")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
