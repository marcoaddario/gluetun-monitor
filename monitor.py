#!/usr/bin/env python3
import os
import sys
import time
import requests
import docker
from datetime import datetime
from typing import Optional

class GluetunMonitor:
    def __init__(self):
        self.docker_client = docker.from_env()
        self.gluetun_container = os.getenv('GLUETUN_CONTAINER', 'gluetun')
        self.bittorrent_container = os.getenv('BITTORRENT_CONTAINER', 'bittorrent')
        self.gluetun_api_url = os.getenv('GLUETUN_API_URL', 'http://gluetun:8000')
        self.check_interval = int(os.getenv('CHECK_INTERVAL', '60'))
        self.notify_url = os.getenv('NOTIFY_URL', '')
        self.notify_method = os.getenv('NOTIFY_METHOD', 'POST')
        self.current_ip: Optional[str] = None
        
    def log(self, message: str):
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f"[{timestamp}] {message}", flush=True)
    
    def get_current_ip(self) -> Optional[str]:
        """Fetch current IP from Gluetun API"""
        try:
            response = requests.get(
                f"{self.gluetun_api_url}/v1/publicip/ip",
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            return data.get('public_ip')
        except requests.exceptions.RequestException as e:
            self.log(f"Error fetching IP from Gluetun API: {e}")
            return None
    
    def restart_container(self, container_name: str) -> bool:
        """Restart a Docker container"""
        try:
            container = self.docker_client.containers.get(container_name)
            self.log(f"Restarting container: {container_name}")
            container.restart()
            self.log(f"Container {container_name} restarted successfully")
            return True
        except docker.errors.NotFound:
            self.log(f"Error: Container {container_name} not found")
            return False
        except docker.errors.APIError as e:
            self.log(f"Error restarting container {container_name}: {e}")
            return False
    
    def send_notification(self, message: str):
        """Send notification via webhook"""
        if not self.notify_url:
            return
        
        try:
            payload = {
                'text': message,
                'content': message,
                'message': message
            }
            
            if self.notify_method.upper() == 'POST':
                response = requests.post(
                    self.notify_url,
                    json=payload,
                    timeout=10
                )
            else:
                response = requests.get(
                    self.notify_url,
                    params={'message': message},
                    timeout=10
                )
            
            response.raise_for_status()
            self.log("Notification sent successfully")
        except requests.exceptions.RequestException as e:
            self.log(f"Error sending notification: {e}")
    
    def check_ip_change(self):
        """Check if IP has changed and restart BitTorrent if needed"""
        new_ip = self.get_current_ip()
        
        if new_ip is None:
            self.log("Unable to fetch current IP, skipping check")
            return
        
        if self.current_ip is None:
            # First run
            self.current_ip = new_ip
            self.log(f"Initial IP detected: {new_ip}")
            return
        
        if new_ip != self.current_ip:
            old_ip = self.current_ip
            self.current_ip = new_ip
            
            self.log(f"IP CHANGE DETECTED! Old: {old_ip} -> New: {new_ip}")
            
            if self.restart_container(self.bittorrent_container):
                message = (
                    f"🔄 Gluetun IP changed from {old_ip} to {new_ip}. "
                    f"BitTorrent container restarted automatically."
                )
                self.send_notification(message)
            else:
                message = (
                    f"⚠️ Gluetun IP changed from {old_ip} to {new_ip}, "
                    f"but failed to restart BitTorrent container!"
                )
                self.send_notification(message)
    
    def run(self):
        """Main monitoring loop"""
        self.log("Gluetun Monitor started")
        self.log(f"Monitoring Gluetun container: {self.gluetun_container}")
        self.log(f"Will restart container: {self.bittorrent_container}")
        self.log(f"Check interval: {self.check_interval} seconds")
        
        if self.notify_url:
            self.log(f"Notifications enabled: {self.notify_url}")
        else:
            self.log("Notifications disabled (no NOTIFY_URL set)")
        
        while True:
            try:
                self.check_ip_change()
            except Exception as e:
                self.log(f"Unexpected error in monitoring loop: {e}")
            
            time.sleep(self.check_interval)

if __name__ == '__main__':
    try:
        monitor = GluetunMonitor()
        monitor.run()
    except KeyboardInterrupt:
        print("\nMonitor stopped by user")
        sys.exit(0)
    except Exception as e:
        print(f"Fatal error: {e}")
        sys.exit(1)