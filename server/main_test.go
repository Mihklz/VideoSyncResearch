package main

import (
	"sync"
	"testing"
	"time"
)

func TestRoom(t *testing.T) {
	cfg.VideoDurationSec = 60
	p := &Peer{host: true, q: make(chan M, 30)}
	g := &Peer{q: make(chan M, 30)}
	r := Room{peers: map[*Peer]bool{p: true, g: true}, seen: map[string]bool{}}
	other := Room{}
	z := 0
	x := 1000.
	m := Msg{V: 1, Type: "seek", CommandId: "1", ExpectedRevision: &z, PositionMs: &x}
	r.command(g, m)
	r.command(&Peer{host: true}, m)
	if r.rev != 0 {
		t.Fatal()
	}
	var wg sync.WaitGroup
	for _, k := range []string{"1", "2"} {
		wg.Add(1)
		go func() {
			defer wg.Done()
			a := m
			a.CommandId = k
			mu.Lock()
			defer mu.Unlock()
			r.command(p, a)
		}()
	}
	wg.Wait()
	if r.rev != 1 || r.p != x || other.rev != 0 {
		t.Fatal()
	}
	z = 1
	for k := range r.seen {
		m.CommandId = k
		r.command(p, m)
	}
	if r.rev != 1 {
		t.Fatal()
	}
	r.apply("play", 0)
	time.Sleep(time.Millisecond * 3)
	r.apply("pause", 0)
	if r.p <= x || r.pos(now()+500) != r.p {
		t.Fatal()
	}
	r.emit("init", g)
	if r.rev != 3 {
		t.Fatal()
	}
}
func TestSlow(t *testing.T) {
	cancelled := false
	p := Peer{q: make(chan M, 1), cancel: func() { cancelled = true }}
	p.send(M{})
	p.send(M{})
	if !cancelled {
		t.Fatal()
	}
}
