package main

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	ws "github.com/gorilla/websocket"
	"log"
	"net/http"
	"os"
	"sync"
	"time"
)

type M = map[string]any

var start = time.Now()

func now() float64 { return float64(time.Since(start)) / 1e6 }
func id() string   { b := make([]byte, 16); rand.Read(b); return hex.EncodeToString(b) }

var epoch = id()
var mu sync.Mutex
var rooms = map[string]*Room{}
var cfg struct {
	TrialSec, SnapshotMs, VideoDurationSec int
	Commands                               []struct {
		Sec, ToSec int
		Action     string
	}
}

type Peer struct {
	name   string
	host   bool
	q      chan M
	cancel context.CancelFunc
}
type Room struct {
	key, secret, method     string
	peers                   map[*Peer]bool
	seen                    map[string]bool
	rev, seq                int
	p, t                    float64
	playing, bench, started bool
	empty                   time.Time
}

func (r *Room) pos(t float64) float64 {
	if r.playing {
		return min(float64(cfg.VideoDurationSec*1000), r.p+t-r.t)
	}
	return r.p
}
func (p *Peer) send(m M) {
	select {
	case p.q <- m:
	default:
		p.cancel()
	}
}
func (r *Room) emit(c string, only *Peer) {
	r.seq++
	names := []string{}
	for p := range r.peers {
		names = append(names, p.name)
	}
	m := M{"v": 1, "type": "state", "roomId": r.key, "epoch": epoch, "rev": r.rev, "seq": r.seq, "cause": c, "mediaId": "test", "anchorMs": r.p, "anchorServerMs": r.t, "playing": r.playing, "sentServerMs": now(), "members": names, "method": r.method}
	for p := range r.peers {
		if only == nil || p == only {
			p.send(m)
		}
	}
}
func (r *Room) apply(a string, x float64) {
	t := now()
	r.p = r.pos(t)
	r.t = t
	switch a {
	case "play":
		r.playing = true
	case "pause", "end":
		r.playing = false
	case "seek":
		r.p = x
	case "snapshot":
		r.emit(a, nil)
		return
	}
	r.rev++
	r.emit(a, nil)
}

type Msg struct {
	V                       int
	Type, RoomId, CommandId string
	ExpectedRevision        *int
	PositionMs              *float64
	T0                      float64
}

func (r *Room) command(p *Peer, m Msg) {
	if !r.peers[p] || !p.host || r.bench || m.V != 1 || m.RoomId != r.key || m.CommandId == "" || r.seen[m.CommandId] || m.ExpectedRevision == nil || *m.ExpectedRevision != r.rev {
		r.emit("reject", p)
		return
	}
	x := 0.
	switch m.Type {
	case "seek":
		if m.PositionMs == nil || *m.PositionMs < 0 || *m.PositionMs > float64(cfg.VideoDurationSec*1000) {
			r.emit("reject", p)
			return
		}
		x = *m.PositionMs
	case "pause", "play":
	default:
		r.emit("reject", p)
		return
	}
	r.seen[m.CommandId] = true
	r.apply(m.Type, x)
}
func (r *Room) run(t float64) {
	for i := 0; i < cfg.TrialSec*1000; i += cfg.SnapshotMs {
		time.Sleep(time.Duration((t + float64(i) - now()) * 1e6))
		mu.Lock()
		a := "snapshot"
		x := 0.
		for _, c := range cfg.Commands {
			if c.Sec*1000 == i {
				a = c.Action
				x = float64(c.ToSec * 1000)
			}
		}
		if a != "snapshot" || r.method != "A" {
			r.apply(a, x)
		}
		mu.Unlock()
	}
}

var origin = os.Getenv("ORIGIN")

func socket(w http.ResponseWriter, h *http.Request) {
	u := ws.Upgrader{CheckOrigin: func(h *http.Request) bool { return h.Header.Get("Origin") == origin }}
	c, e := u.Upgrade(w, h, nil)
	if e != nil {
		return
	}
	defer c.Close()
	c.SetReadLimit(4096)
	c.SetReadDeadline(time.Now().Add(10 * time.Second))
	var j struct {
		V                    int
		RoomId, Secret, Name string
	}
	if c.ReadJSON(&j) != nil || j.V != 1 || len(j.Name) > 100 {
		return
	}
	c.SetReadDeadline(time.Time{})
	ctx, cancel := context.WithCancel(h.Context())
	defer cancel()
	mu.Lock()
	r := rooms[j.RoomId]
	if r == nil {
		mu.Unlock()
		return
	}
	p := &Peer{j.Name, j.Secret == r.secret, make(chan M, 64), cancel}
	r.peers[p] = true
	r.emit("init", p)
	r.emit("members", nil)
	mu.Unlock()
	defer func() { mu.Lock(); delete(r.peers, p); r.empty = time.Now(); r.emit("members", nil); mu.Unlock() }()
	go func() {
		defer c.Close()
		for {
			select {
			case <-ctx.Done():
				return
			case m := <-p.q:
				c.SetWriteDeadline(time.Now().Add(time.Second * 3))
				if m["type"] == "clock" {
					m["t2"] = now()
				}
				if c.WriteJSON(m) != nil {
					return
				}
			}
		}
	}()
	for {
		var m Msg
		if c.ReadJSON(&m) != nil {
			return
		}
		if m.Type == "clock" && m.V == 1 {
			p.send(M{"type": "clock", "t0": m.T0, "t1": now()})
			continue
		}
		mu.Lock()
		r.command(p, m)
		mu.Unlock()
	}
}
func main() {
	if origin == "" {
		origin = "http://127.0.0.1:3000"
	}
	b, _ := os.ReadFile("experiment.json")
	if json.Unmarshal(b, &cfg) != nil || cfg.SnapshotMs <= 0 {
		panic("config")
	}
	http.HandleFunc("/ws", socket)
	http.HandleFunc("/", func(w http.ResponseWriter, h *http.Request) {
		if o := h.Header.Get("Origin"); o != "" && o != origin {
			http.Error(w, "origin", 403)
			return
		}
		w.Header().Set("Access-Control-Allow-Origin", origin)
		out := json.NewEncoder(w)
		switch h.URL.Path {
		case "/video":
			http.ServeFile(w, h, "video.webm")
		case "/health":
			out.Encode(epoch)
		case "/clock":
			out.Encode(M{"t1": now(), "t2": now()})
		case "/room":
			a := h.FormValue("method")
			bench := h.FormValue("bench") == "1"
			if h.Method != "POST" || (a != "A" && a != "B" && a != "C") || bench && os.Getenv("BENCH") != "1" {
				http.Error(w, "invalid", 400)
				return
			}
			r := &Room{key: id(), secret: id(), method: a, bench: bench, empty: time.Now(), peers: map[*Peer]bool{}, seen: map[string]bool{}}
			mu.Lock()
			rooms[r.key] = r
			mu.Unlock()
			out.Encode(M{"roomId": r.key, "secret": r.secret})
		case "/start":
			key, s := h.FormValue("room"), h.FormValue("secret")
			mu.Lock()
			r := rooms[key]
			if r == nil || !r.bench || r.started || r.secret != s || h.Method != "POST" {
				mu.Unlock()
				http.Error(w, "invalid", 403)
				return
			}
			r.started = true
			mu.Unlock()
			t := now() + 3000
			go r.run(t)
			out.Encode(t)
		default:
			http.NotFound(w, h)
		}
	})
	go func() {
		i := 0
		for range time.Tick(50 * time.Millisecond) {
			i++
			mu.Lock()
			for k, r := range rooms {
				if len(r.peers) == 0 && time.Since(r.empty) > 10*time.Minute {
					delete(rooms, k)
					continue
				}
				if !r.bench {
					if r.playing && r.pos(now()) >= float64(cfg.VideoDurationSec*1000) {
						r.apply("end", 0)
					} else if i%20 == 0 && r.method != "A" {
						r.apply("snapshot", 0)
					}
				}
			}
			mu.Unlock()
		}
	}()
	addr := "127.0.0.1:8081"
	if os.Getenv("CONTAINER") == "1" && os.Getenv("BENCH") != "1" {
		addr = ":8081"
	}
	log.Fatal(http.ListenAndServe(addr, nil))
}
