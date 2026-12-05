"""
# WebDashboard.py
# Non-blocking manager web dashboard (subclass of Net.WebServer) with login, /api/stats, and refill
# Author: Joseph Londono
"""

import json
from Log import *

try:
    from Net import WebServer
except ImportError:
    class WebServer:
        def __init__(self, net):
            self._net = net

        def parse_data(self, data):
            params = {}
            if data:
                for pair in data.split("&"):
                    if "=" in pair:
                        k, v = pair.split("=", 1)
                        params[k] = v
            return params


class WebDashboard(WebServer):
    """
    Lightweight, non-blocking manager dashboard running on the Raspberry Pi Pico 2 W.
    Call start(port=80) once after Wi-Fi connects, then call poll() inside the 50 ms main loop.

    Parameters:
    ----------
    net : Net
        Connected Net instance from Net.py
    stand : DisplayStand
        DisplayStand instance holding the 3 product slots
    logger : EventLogger
        EventLogger instance for pickup statistics
    password : str
        Manager dashboard password (loaded from secrets.py)

    Examples:
    ---------
    1. dash = WebDashboard(net, stand, logger, password="admin")
    2. dash.start(port=80)
    3. dash.poll()
    """

    def __init__(self, net, stand, logger, password):
        super().__init__(net)
        self.stand = stand
        self.logger = logger
        self.password = password
        self.isLoggedIn = False
        self._socket = None

    def login(self, password):
        """
        Validate the manager password and update isLoggedIn.

        Parameters:
        ----------
        password : str
            Password submitted by the user

        Examples:
        ---------
        1. ok = dash.login("admin")
        """
        if password == self.password:
            self.isLoggedIn = True
            Log.i("WebDashboard: manager logged in")
            return True
        Log.w("WebDashboard: invalid login attempt")
        return False

    def logout(self):
        """Log out the manager."""
        self.isLoggedIn = False
        Log.i("WebDashboard: manager logged out")

    def startRefill(self, slotId):
        """
        Trigger refill on a slot if and only if the manager is logged in
        and the slot is in Needs Refill.

        Parameters:
        ----------
        slotId : int
            Slot number (1, 2, or 3)

        Examples:
        ---------
        1. ok = dash.startRefill(1)
        """
        if not self.isLoggedIn:
            Log.w("WebDashboard: refill denied (not logged in)")
            return False
        return self.stand.startRefill(slotId)

    def showRefillAlerts(self):
        """
        Return HTML snippet highlighting any slots that currently need a refill.

        Examples:
        ---------
        1. html_alerts = dash.showRefillAlerts()
        """
        alerts = [s for s in self.stand.slots if s.status == s.NEEDS_REFILL]
        if not alerts:
            return "<p style='color:green;'>All slots stocked.</p>"
        items = "".join(
            f"<li><b>Slot {s.slotId} ({s.product.name})</b> needs refill!</li>"
            for s in alerts
        )
        return f"<div style='background:#ffe5e5;padding:10px;border:1px solid #c00;'><b>Refill Alerts:</b><ul>{items}</ul></div>"

    def getStatsJSON(self):
        """
        Build and return the JSON payload for /api/stats.

        Examples:
        ---------
        1. payload = dash.getStatsJSON()
        """
        slots_data = []
        for s in self.stand.slots:
            p = s.product
            slots_data.append({
                "slotId": s.slotId,
                "product": p.name,
                "price": p.price,
                "status": s.status,
                "pickups": self.logger.getPickupCount(p),
                "avgHoldSeconds": self.logger.getAvgHoldTime(p),
                "notReturned": self.logger.getNotReturnedCount(p),
                "interestScore": self.logger.getInterestScore(p),
            })
        payload = {
            "standId": self.stand.standId,
            "location": self.stand.location,
            "slots": slots_data,
            "recentEvents": self.logger.getRecentEvents(10),
        }
        return json.dumps(payload)

    def _login_html(self, error=""):
        err_html = f"<p style='color:red;'>{error}</p>" if error else ""
        return f"""<!DOCTYPE html>
<html><head><title>Pick Me Up - Manager Login</title>
<meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="font-family:Arial,sans-serif;max-width:400px;margin:40px auto;padding:16px;">
<h2>Pick Me Up Manager Login</h2>
{err_html}
<form method="POST" action="/login">
  <label>Password:</label><br>
  <input type="password" name="password" style="width:100%;padding:8px;margin:8px 0;" required>
  <button type="submit" style="padding:8px 16px;">Log In</button>
</form>
</body></html>"""

    def generate_html(self, params=None):
        """
        Build the manager dashboard HTML page (or login page if not logged in).

        Parameters:
        ----------
        params : dict, optional
            Parsed query or form parameters (default: None)

        Examples:
        ---------
        1. html = dash.generate_html()
        """
        if not self.isLoggedIn:
            return self._login_html()

        rows = ""
        for s in self.stand.slots:
            p = s.product
            refill_btn = (
                f"<form method='POST' action='/refill' style='margin:0;'>"
                f"<input type='hidden' name='slot' value='{s.slotId}'>"
                f"<button type='submit'>Start Refill</button></form>"
                if s.status == s.NEEDS_REFILL
                else "-"
            )
            rows += (
                f"<tr><td>{s.slotId}</td><td>{p.name}</td><td>${int(p.price)}</td>"
                f"<td><b>{s.status}</b></td>"
                f"<td>{self.logger.getPickupCount(p)}</td>"
                f"<td>{self.logger.getAvgHoldTime(p)}s</td>"
                f"<td>{self.logger.getNotReturnedCount(p)}</td>"
                f"<td>{self.logger.getInterestScore(p)}</td>"
                f"<td>{refill_btn}</td></tr>"
            )

        events_rows = ""
        for ev in self.logger.getRecentEvents(10):
            outcome = "Returned" if ev["isReturned"] else "Not Returned"
            events_rows += (
                f"<tr><td>{ev['slotId']}</td><td>{ev['product']}</td>"
                f"<td>{ev['holdSeconds']}s</td><td>{outcome}</td><td>{ev['classification']}</td></tr>"
            )

        return f"""<!DOCTYPE html>
<html><head><title>Pick Me Up Dashboard</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="5">
<style>
body{{font-family:Arial,sans-serif;max-width:800px;margin:20px auto;padding:12px;}}
table{{border-collapse:collapse;width:100%;margin:12px 0;}}
th,td{{border:1px solid #ccc;padding:8px;text-align:left;}}
th{{background:#f2f2f2;}}
</style></head>
<body>
<div style="display:flex;justify-content:space-between;align-items:center;">
  <h2>Pick Me Up - Manager Dashboard</h2>
  <form method="POST" action="/logout"><button type="submit">Log Out</button></form>
</div>
{self.showRefillAlerts()}
<h3>Slots &amp; Product Statistics</h3>
<table>
  <tr><th>Slot</th><th>Product</th><th>Price</th><th>Status</th><th>Pickups</th><th>Avg Hold</th><th>Not Ret.</th><th>Score</th><th>Action</th></tr>
  {rows}
</table>
<h3>Recent Events</h3>
<table>
  <tr><th>Slot</th><th>Product</th><th>Hold</th><th>Outcome</th><th>Class</th></tr>
  {events_rows or "<tr><td colspan='5'>No events recorded yet.</td></tr>"}
</table>
<p><small>JSON API: <a href="/api/stats">/api/stats</a> (auto-refreshes every 5s)</small></p>
</body></html>"""

    def start(self, port=80):
        """
        Open a non-blocking TCP listening socket on the given port.

        Parameters:
        ----------
        port : int, optional
            TCP port to listen on (default: 80)

        Examples:
        ---------
        1. dash.start(80)
        """
        import socket

        addr = socket.getaddrinfo("0.0.0.0", port)[0][-1]
        s = socket.socket()
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        except Exception:
            pass
        s.bind(addr)
        s.listen(2)
        s.setblocking(False)
        self._socket = s
        ip = self._net.getLocalIp() if self._net else "localhost"
        Log.i(f"WebDashboard: listening on http://{ip}:{port}")

    def stop(self):
        """Close the listening socket cleanly."""
        if self._socket is not None:
            try:
                self._socket.close()
            except Exception:
                pass
            self._socket = None
            Log.i("WebDashboard: stopped")

    def _parse_http(self, raw_text):
        """Extract (method, path, params) from a raw HTTP request string."""
        lines = raw_text.split("\r\n")
        if not lines or not lines[0]:
            return "GET", "/", {}
        parts = lines[0].split(" ")
        method = parts[0] if len(parts) > 0 else "GET"
        full_url = parts[1] if len(parts) > 1 else "/"
        if "?" in full_url:
            path, query = full_url.split("?", 1)
            params = self.parse_data(query)
        else:
            path = full_url
            params = {}
        if method == "POST" and "\r\n\r\n" in raw_text:
            body = raw_text.split("\r\n\r\n", 1)[1]
            params.update(self.parse_data(body))
        return method, path, params

    def handleRequest(self, raw_text):
        """
        Route one HTTP request and return a full HTTP response string.

        Parameters:
        ----------
        raw_text : str
            Decoded raw HTTP request

        Examples:
        ---------
        1. resp = dash.handleRequest("GET /api/stats HTTP/1.1\r\n\r\n")
        """
        method, path, params = self._parse_http(raw_text)

        if path == "/login" and method == "POST":
            if self.login(params.get("password", "")):
                return "HTTP/1.1 303 See Other\r\nLocation: /\r\nConnection: close\r\n\r\n"
            body = self._login_html("Incorrect password. Please try again.")
            return f"HTTP/1.1 401 Unauthorized\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n{body}"

        if path == "/logout" and method == "POST":
            self.logout()
            return "HTTP/1.1 303 See Other\r\nLocation: /\r\nConnection: close\r\n\r\n"

        if path == "/api/stats":
            if not self.isLoggedIn:
                return 'HTTP/1.1 401 Unauthorized\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n{"error":"Unauthorized"}'
            body = self.getStatsJSON()
            return f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n{body}"

        if path == "/refill":
            if not self.isLoggedIn:
                return 'HTTP/1.1 401 Unauthorized\r\nContent-Type: text/plain\r\nConnection: close\r\n\r\nUnauthorized'
            try:
                slot_id = int(params.get("slot", "0"))
            except ValueError:
                slot_id = 0
            self.startRefill(slot_id)
            return "HTTP/1.1 303 See Other\r\nLocation: /\r\nConnection: close\r\n\r\n"

        html = self.generate_html(params)
        return f"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n{html}"

    def poll(self):
        """
        Accept and handle one pending HTTP client if available (non-blocking).

        Examples:
        ---------
        1. dash.poll()
        """
        if self._socket is None:
            return
        cl = None
        try:
            cl, addr = self._socket.accept()
        except OSError:
            return

        Log.i(f"WebDashboard: client connected from {addr}")
        try:
            cl.settimeout(1.0)
            req_bytes = cl.recv(1024)
            if req_bytes:
                if b"\r\n\r\n" in req_bytes:
                    hdrs, body = req_bytes.split(b"\r\n\r\n", 1)
                    content_len = 0
                    for line in hdrs.split(b"\r\n"):
                        if line.lower().startswith(b"content-length:"):
                            try:
                                content_len = int(line.split(b":", 1)[1].strip())
                            except ValueError:
                                pass
                            break
                    while len(body) < content_len and len(req_bytes) < 2048:
                        chunk = cl.recv(512)
                        if not chunk:
                            break
                        body += chunk
                        req_bytes = hdrs + b"\r\n\r\n" + body
                raw_text = req_bytes.decode("utf-8", "ignore")
                response = self.handleRequest(raw_text)
                cl.sendall(response.encode("utf-8"))
        except Exception as e:
            Log.e(f"WebDashboard: request error: {e}")
        finally:
            if cl is not None:
                try:
                    cl.close()
                except Exception:
                    pass


if __name__ == "__main__":
    from Product import Product
    from LightSensor import LightSensor
    from ProductSlot import ProductSlot
    from DisplayStand import DisplayStand
    from EventLogger import EventLogger

    logger = EventLogger("_test_dash.json")
    stand = DisplayStand(1, "Test", logger=logger)
    s1 = ProductSlot(1, Product(1, "Laptop", 499), LightSensor(26))
    stand.addSlot(s1)

    dash = WebDashboard(None, stand, logger, password="secret")

    # Security checks: unauthorized access denied
    assert "401 Unauthorized" in dash.handleRequest("GET /api/stats HTTP/1.1\r\n\r\n")
    assert "401 Unauthorized" in dash.handleRequest("POST /refill HTTP/1.1\r\n\r\nslot=1")
    assert dash.login("wrong") is False

    # Valid login allows stats & eligible refill only
    assert dash.login("secret") is True
    assert "200 OK" in dash.handleRequest("GET /api/stats HTTP/1.1\r\n\r\n")
    assert dash.startRefill(1) is False  # Slot 1 is Ready, not Needs Refill

    s1.status = ProductSlot.NEEDS_REFILL
    assert dash.startRefill(1) is True
    assert s1.status == ProductSlot.REFILLING

    Log.i("Testing complete - WebDashboard security and routing checks passed")
