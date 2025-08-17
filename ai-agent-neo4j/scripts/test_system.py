#!/usr/bin/env python3
"""
System Test Script for AI Agent
Tests all major functionality to ensure the system is working correctly.
"""

import requests
import json
import time
import sys
from typing import Dict, Any

class SystemTester:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.tests_passed = 0
        self.tests_failed = 0
    
    def log(self, message: str, level: str = "INFO"):
        colors = {
            "INFO": "\033[0;34m",
            "SUCCESS": "\033[0;32m", 
            "ERROR": "\033[0;31m",
            "WARNING": "\033[1;33m"
        }
        reset = "\033[0m"
        print(f"{colors.get(level, '')}{message}{reset}")
    
    def test_health_check(self) -> bool:
        """Test the health check endpoint"""
        try:
            response = self.session.get(f"{self.base_url}/health", timeout=10)
            if response.status_code == 200:
                data = response.json()
                self.log("✅ Health check passed", "SUCCESS")
                self.log(f"   Status: {data.get('status')}")
                return True
            else:
                self.log(f"❌ Health check failed: {response.status_code}", "ERROR")
                return False
        except Exception as e:
            self.log(f"❌ Health check failed: {e}", "ERROR")
            return False
    
    def test_chat_endpoint(self) -> bool:
        """Test the chat endpoint"""
        try:
            payload = {"message": "Hello, AI Agent!"}
            response = self.session.post(
                f"{self.base_url}/chat", 
                json=payload, 
                timeout=30
            )
            if response.status_code == 200:
                data = response.json()
                self.log("✅ Chat endpoint test passed", "SUCCESS")
                self.log(f"   Response: {data.get('response')[:100]}...")
                return True
            else:
                self.log(f"❌ Chat endpoint failed: {response.status_code}", "ERROR")
                return False
        except Exception as e:
            self.log(f"❌ Chat endpoint failed: {e}", "ERROR")
            return False
    
    def test_create_project(self) -> bool:
        """Test project creation"""
        try:
            payload = {
                "name": "Test Solar Farm",
                "description": "A test solar farm project for system validation",
                "owner": "test-user"
            }
            response = self.session.post(
                f"{self.base_url}/projects",
                json=payload,
                timeout=30
            )
            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    self.log("✅ Project creation test passed", "SUCCESS")
                    self.log(f"   Project ID: {data.get('data', {}).get('project_id')}")
                    return True
                else:
                    self.log(f"❌ Project creation failed: {data.get('message')}", "ERROR")
                    return False
            else:
                self.log(f"❌ Project creation failed: {response.status_code}", "ERROR")
                return False
        except Exception as e:
            self.log(f"❌ Project creation failed: {e}", "ERROR")
            return False
    
    def test_list_projects(self) -> bool:
        """Test listing projects"""
        try:
            response = self.session.get(f"{self.base_url}/projects", timeout=10)
            if response.status_code == 200:
                data = response.json()
                projects = data.get("projects", [])
                self.log("✅ List projects test passed", "SUCCESS")
                self.log(f"   Found {len(projects)} projects")
                return True
            else:
                self.log(f"❌ List projects failed: {response.status_code}", "ERROR")
                return False
        except Exception as e:
            self.log(f"❌ List projects failed: {e}", "ERROR")
            return False
    
    def test_semantic_search(self) -> bool:
        """Test semantic search"""
        try:
            payload = {
                "query": "solar energy project",
                "labels": ["Project", "ProcessTemplate"],
                "limit": 5
            }
            response = self.session.post(
                f"{self.base_url}/search",
                json=payload,
                timeout=30
            )
            if response.status_code == 200:
                data = response.json()
                results = data.get("results", [])
                self.log("✅ Semantic search test passed", "SUCCESS")
                self.log(f"   Found {len(results)} results")
                return True
            else:
                self.log(f"❌ Semantic search failed: {response.status_code}", "ERROR")
                return False
        except Exception as e:
            self.log(f"❌ Semantic search failed: {e}", "ERROR")
            return False
    
    def test_process_creation(self) -> bool:
        """Test process template creation"""
        try:
            payload = {
                "name": "Test Interconnection Process",
                "description": "A test process for grid interconnection",
                "owner": "grid-ops",
                "tasks": [
                    {
                        "name": "Submit Application",
                        "description": "Submit the interconnection application",
                        "acceptance": "Application submitted and acknowledged"
                    },
                    {
                        "name": "Technical Review",
                        "description": "Conduct technical review of the application", 
                        "acceptance": "Technical review completed and approved"
                    }
                ]
            }
            response = self.session.post(
                f"{self.base_url}/processes",
                json=payload,
                timeout=30
            )
            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    self.log("✅ Process creation test passed", "SUCCESS")
                    self.log(f"   Process ID: {data.get('data', {}).get('template_id')}")
                    return True
                else:
                    self.log(f"❌ Process creation failed: {data.get('message')}", "ERROR")
                    return False
            else:
                self.log(f"❌ Process creation failed: {response.status_code}", "ERROR")
                return False
        except Exception as e:
            self.log(f"❌ Process creation failed: {e}", "ERROR")
            return False
    
    def wait_for_server(self, max_wait: int = 60) -> bool:
        """Wait for the server to be ready"""
        self.log("Waiting for server to be ready...")
        for i in range(max_wait):
            try:
                response = self.session.get(f"{self.base_url}/health", timeout=5)
                if response.status_code == 200:
                    self.log("Server is ready!", "SUCCESS")
                    return True
            except:
                pass
            time.sleep(1)
        
        self.log("Server failed to start within timeout", "ERROR")
        return False
    
    def run_all_tests(self) -> bool:
        """Run all system tests"""
        self.log("🚀 Starting AI Agent System Tests", "INFO")
        self.log("=" * 50, "INFO")
        
        # Wait for server
        if not self.wait_for_server():
            return False
        
        # Run tests
        tests = [
            ("Health Check", self.test_health_check),
            ("Chat Endpoint", self.test_chat_endpoint),
            ("Create Project", self.test_create_project),
            ("List Projects", self.test_list_projects),
            ("Process Creation", self.test_process_creation),
            ("Semantic Search", self.test_semantic_search),
        ]
        
        for test_name, test_func in tests:
            self.log(f"\n🧪 Running test: {test_name}")
            try:
                if test_func():
                    self.tests_passed += 1
                else:
                    self.tests_failed += 1
            except Exception as e:
                self.log(f"❌ Test {test_name} crashed: {e}", "ERROR")
                self.tests_failed += 1
        
        # Summary
        self.log("\n" + "=" * 50, "INFO")
        self.log(f"📊 Test Results: {self.tests_passed} passed, {self.tests_failed} failed")
        
        if self.tests_failed == 0:
            self.log("🎉 All tests passed! System is working correctly.", "SUCCESS")
            return True
        else:
            self.log(f"❌ {self.tests_failed} tests failed. Please check the logs.", "ERROR")
            return False

def main():
    """Main test function"""
    import argparse
    parser = argparse.ArgumentParser(description="Test AI Agent System")
    parser.add_argument("--url", default="http://localhost:8000", 
                       help="Base URL for the AI Agent API")
    args = parser.parse_args()
    
    tester = SystemTester(args.url)
    success = tester.run_all_tests()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()