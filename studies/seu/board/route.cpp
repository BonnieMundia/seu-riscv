// route.cpp - wires the board on its two outer layers (KiCad has no autorouter).
// Method: every connection is a cheapest path on a 0.1 mm grid (A*). Wires may first cross; crossings
// then get more expensive every round and the nets involved are laid again, until none is left
// ("negotiated congestion", the PathFinder idea of McMurchie and Ebeling, 1995).
// in:  W H nets | "pad x0 y0 x1 y1 layers net" | "hole x y r" | "net id n / pad indices" | "drop id pad zone" | "zone ..."
// out: "seg net layer x0 y0 x1 y1", "via net x y"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <queue>
#include <set>
#include <sstream>
#include <vector>
using namespace std;
const double G = .1, TRACK = .15, CLEAR = .15, VIA = .6, EDGE = .55;
int W, H, N;
struct Pad { double x0, y0, x1, y1; int layers, net; };
struct Job { int net; vector<int> pads; int zone = -1; vector<int> path[2], vias, ownT[2], ownV; };   // zone >= 0: end in a via inside it
vector<Pad> pads; vector<Job> jobs; vector<vector<array<double, 4>>> zones;
vector<int> fixT[2], fixV; vector<unsigned short> occT[2], occV; vector<float> hisT[2], hisV;
inline int at(int x, int y) { return y * W + x; }
void claim(vector<int>& m, double x0, double y0, double x1, double y1, double grow, int net) {
  for (int y = max(0, (int)ceil((y0 - grow) / G)); y <= min(H - 1, (int)floor((y1 + grow) / G)); y++)
    for (int x = max(0, (int)ceil((x0 - grow) / G)); x <= min(W - 1, (int)floor((x1 + grow) / G)); x++) {
      double dx = max({x0 - x * G, 0., x * G - x1}), dy = max({y0 - y * G, 0., y * G - y1});
      if (dx * dx + dy * dy >= grow * grow - 1e-9) continue;
      int& c = m[at(x, y)]; c = (c == 0 || c == net) ? net : -1;
    }
}
vector<pair<int, int>> disc(double r) { vector<pair<int, int>> d; int n = r / G + 1; for (int y = -n; y <= n; y++) for (int x = -n; x <= n; x++) if (hypot(x, y) * G < r - 1e-6) d.push_back({x, y}); return d; }
int main(int argc, char** argv) {
  ifstream in(argv[1]); string line; double bw, bh;
  vector<array<double, 3>> holes;
  while (getline(in, line)) {
    stringstream s(line); string k; s >> k;
    if (k == "size") { s >> bw >> bh >> N; W = round(bw / G) + 1; H = round(bh / G) + 1; }
    if (k == "pad") { Pad p; s >> p.x0 >> p.y0 >> p.x1 >> p.y1 >> p.layers >> p.net; pads.push_back(p); }
    if (k == "hole") { array<double, 3> h; s >> h[0] >> h[1] >> h[2]; holes.push_back(h); }
    if (k == "net") { Job j; s >> j.net; int p; while (s >> p) j.pads.push_back(p); jobs.push_back(j); }
    if (k == "drop") { Job j; int p; s >> j.net >> p >> j.zone; j.pads = {p}; jobs.push_back(j); }
    if (k == "zone") { int z; array<double, 4> r; s >> z; if ((int)zones.size() <= z) zones.resize(z + 1); while (s >> r[0] >> r[1] >> r[2] >> r[3]) zones[z].push_back(r); }
  }
  for (int l = 0; l < 2; l++) { fixT[l].assign(W * H, 0); occT[l].assign(W * H, 0); hisT[l].assign(W * H, 0); }
  fixV.assign(W * H, 0); occV.assign(W * H, 0); hisV.assign(W * H, 0);
  for (auto& p : pads) {
    int n = p.net ? p.net : -1;
    for (int l = 0; l < 2; l++) if (p.layers >> l & 1) claim(fixT[l], p.x0, p.y0, p.x1, p.y1, CLEAR + TRACK / 2, n);
    claim(fixV, p.x0, p.y0, p.x1, p.y1, CLEAR + VIA / 2, n); claim(fixV, p.x0, p.y0, p.x1, p.y1, VIA / 2, -1);   // no via in a pad
  }
  for (auto& h : holes) { for (int l = 0; l < 2; l++) claim(fixT[l], h[0], h[1], h[0], h[1], h[2] + .3 + TRACK / 2, -1); claim(fixV, h[0], h[1], h[0], h[1], h[2] + .3 + VIA / 2, -1); }
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { double e = min({x * G, y * G, bw - x * G, bh - y * G}); if (e < EDGE + TRACK / 2) fixT[0][at(x, y)] = fixT[1][at(x, y)] = -1; if (e < EDGE + VIA / 2) fixV[at(x, y)] = -1; }
  auto dTT = disc(TRACK + CLEAR), dTV = disc(TRACK / 2 + CLEAR + VIA / 2), dVV = disc(VIA + CLEAR);
  vector<int> stamp(W * H, 0); int tick = 0;
  auto spread = [&](vector<int>& out, const vector<int>& a, const vector<pair<int, int>>& da, const vector<int>& b, const vector<pair<int, int>>& db) {
    tick++; out.clear();
    for (int k = 0; k < 2; k++) for (int c : k ? b : a) for (auto& d : k ? db : da) { int x = c % W + d.first, y = c / W + d.second; if (x < 0 || y < 0 || x >= W || y >= H) continue; int i = at(x, y); if (stamp[i] != tick) { stamp[i] = tick; out.push_back(i); } }
  };
  auto place = [&](Job& j, int s) {
    if (s > 0) { vector<int> both = j.path[0]; both.insert(both.end(), j.path[1].begin(), j.path[1].end()); for (int l = 0; l < 2; l++) spread(j.ownT[l], j.path[l], dTT, j.vias, dTV); spread(j.ownV, both, dTV, j.vias, dVV); }
    for (int l = 0; l < 2; l++) for (int c : j.ownT[l]) occT[l][c] += s; for (int c : j.ownV) occV[c] += s;
  };
  vector<float> cost(2 * W * H); vector<int> from(2 * W * H), seen(2 * W * H, 0); vector<char> goal(2 * W * H); int run = 0; double pres = .6;
  auto route = [&](Job& j) -> bool {
    for (int l = 0; l < 2; l++) j.path[l].clear(); j.vias.clear();
    vector<int> tree; set<int> left(j.pads.begin(), j.pads.end());
    auto cells = [&](int p) { vector<int> c; auto& q = pads[p]; double in = .25 * min(q.x1 - q.x0, q.y1 - q.y0);   // stay off the rounded corners
      for (int l = 0; l < 2; l++) if (q.layers >> l & 1) for (int y = ceil((q.y0 + in) / G - 1e-6); y <= floor((q.y1 - in) / G + 1e-6); y++) for (int x = ceil((q.x0 + in) / G - 1e-6); x <= floor((q.x1 - in) / G + 1e-6); x++) c.push_back(l * W * H + at(x, y)); return c; };
    { int p = j.pads[0]; tree = cells(p); left.erase(p); }
    while (!left.empty() || j.zone >= 0) {
      run++; vector<int> marks; double gx0 = 1e9, gy0 = 1e9, gx1 = -1e9, gy1 = -1e9;
      if (j.zone < 0) for (int p : left) { for (int c : cells(p)) { goal[c] = 1; marks.push_back(c); } gx0 = min(gx0, pads[p].x0 / G); gy0 = min(gy0, pads[p].y0 / G); gx1 = max(gx1, pads[p].x1 / G); gy1 = max(gy1, pads[p].y1 / G); }
      auto h = [&](int c) { if (j.zone >= 0) return 0.; c %= W * H; double dx = max({gx0 - c % W, 0., c % W - gx1}), dy = max({gy0 - c / W, 0., c / W - gy1}); return max(dx, dy) + .414 * min(dx, dy); };
      priority_queue<pair<float, int>, vector<pair<float, int>>, greater<>> q;
      for (int c : tree) { seen[c] = run; cost[c] = 0; from[c] = -1; q.push({(float)h(c), c}); }
      int end = -1;
      while (!q.empty()) {
        float f = q.top().first; int c = q.top().second; q.pop(); if (f > cost[c] + h(c) + 1e-3) continue;
        int l = c / (W * H), i = c % (W * H), x = i % W, y = i / W;
        bool viaOK = (fixV[i] == 0 || fixV[i] == j.net) && fixT[!l][i] != -1 && (fixT[!l][i] == 0 || fixT[!l][i] == j.net);
        double vc = 14 + pres * 8 * occV[i] + hisV[i];
        if (j.zone >= 0) { if (viaOK) for (auto& r : zones[j.zone]) if (x * G > r[0] + .5 && y * G > r[1] + .5 && x * G < r[2] - .5 && y * G < r[3] - .5) { if (occV[i] == 0 || pres > 0) end = c; }
          if (end >= 0 && occV[i] && cost[c] + vc < 400) { bool ok = occV[i] == 0; if (!ok && pres > 1) end = -1; } }
        else if (goal[c]) end = c;
        if (end >= 0) break;
        auto go = [&](int n, double w) { double k = cost[c] + w; if (seen[n] != run || k < cost[n] - 1e-4) { seen[n] = run; cost[n] = k; from[n] = c; q.push({(float)(k + h(n)), n}); } };
        for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) if (dx || dy) {
          int X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= W || Y >= H) continue; int n = at(X, Y); if (fixT[l][n] && fixT[l][n] != j.net) continue;
          double w = dx && dy ? 1.414 : 1.; if (l == 0 ? (dy && !dx) : (dx && !dy)) w *= 1.35;     // top mostly sideways, bottom mostly up and down
          go(l * W * H + n, w + pres * 3 * occT[l][n] + hisT[l][n]);
        }
        if (viaOK) go(!l * W * H + i, vc);
      }
      for (int c : marks) goal[c] = 0;
      if (end < 0) return false;
      if (j.zone >= 0) j.vias.push_back(end % (W * H));
      for (int c = end; c >= 0; c = from[c]) { tree.push_back(c); j.path[c / (W * H)].push_back(c % (W * H)); if (from[c] >= 0 && c / (W * H) != from[c] / (W * H)) j.vias.push_back(c % (W * H)); }
      if (j.zone >= 0) break;
      for (auto p = left.begin(); p != left.end();) { bool hit = false; for (int c : cells(*p)) if (c == end) hit = true; if (hit) { for (int c : cells(*p)) tree.push_back(c); p = left.erase(p); } else ++p; }
    }
    return true;
  };
  sort(jobs.begin(), jobs.end(), [](const Job& a, const Job& b) { return (a.zone >= 0) > (b.zone >= 0); });
  vector<char> dirty(jobs.size(), 1); int bad = 0;
  for (int round = 0; round < 160; round++) {
    for (size_t k = 0; k < jobs.size(); k++) if (dirty[k]) { if (round) place(jobs[k], -1); if (!route(jobs[k])) { fprintf(stderr, "no way at all for net %d pad %d\n", jobs[k].net, jobs[k].pads[0]); return 1; } place(jobs[k], 1); }
    bad = 0;
    for (size_t k = 0; k < jobs.size(); k++) { auto& j = jobs[k]; dirty[k] = 0; for (int l = 0; l < 2; l++) for (int c : j.path[l]) if (occT[l][c] > 1) { dirty[k] = 1; hisT[l][c] += 1; } for (int c : j.vias) if (occV[c] > 1) { dirty[k] = 1; hisV[c] += 4; } bad += dirty[k]; }
    if (round % 10 == 0 || !bad) fprintf(stderr, "round %d: %d of %zu connections in conflict\n", round, bad, jobs.size());
    if (!bad) break; pres = min(pres * 1.25, 60.);
  }
  // Write each connection as straight pieces. Consecutive cells were pushed in order; a jump starts a new piece.
  for (auto& j : jobs) {
    for (int l = 0; l < 2; l++) { set<pair<int, int>> done; auto& p = j.path[l]; size_t a = 0;
      auto step = [&](size_t i) { return p[i + 1] - p[i]; };
      auto near = [&](size_t i) { return i + 1 < p.size() && abs(p[i] % W - p[i + 1] % W) <= 1 && abs(p[i] / W - p[i + 1] / W) <= 1 && p[i] != p[i + 1]; };
      while (a + 1 < p.size()) { if (!near(a)) { a++; continue; } size_t b = a + 1; while (near(b) && step(b) == step(a)) b++; if (done.insert({p[a], p[b]}).second) printf("seg %d %d %.2f %.2f %.2f %.2f\n", j.net, l, (p[a] % W) * G, (p[a] / W) * G, (p[b] % W) * G, (p[b] / W) * G); a = b; } }
    set<int> v(j.vias.begin(), j.vias.end()); for (int c : v) printf("via %d %.2f %.2f\n", j.net, (c % W) * G, (c / W) * G);
  }
  return bad ? 2 : 0;
}
