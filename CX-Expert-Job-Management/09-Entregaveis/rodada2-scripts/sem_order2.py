import threading, time, random, collections
random.seed(7)

def trial(hold, n=4, stagger=0.2):
    sem = threading.BoundedSemaphore(1); sem.acquire()
    order, lock = [], threading.Lock()
    def waiter(i):
        got = sem.acquire(blocking=False)
        while not got:
            got = sem.acquire(timeout=1.0)   # laco de AnalysisJobRunner.run (jobs.py:362-369)
        with lock: order.append(i)
        time.sleep(0.02); sem.release()
    ts = []
    for i in range(n):
        t = threading.Thread(target=waiter, args=(i,)); t.start(); ts.append(t); time.sleep(stagger)
    time.sleep(max(hold - n * stagger, 0)); sem.release()
    for t in ts: t.join()
    return order

N = 40; fifo = 0; bad = collections.Counter()
for _ in range(N):
    hold = random.uniform(1.0, 3.0)
    o = trial(hold)
    if o == sorted(o): fifo += 1
    else: bad[tuple(o)] += 1
print(f"chegadas 0..3 espaçadas de 0,2 s, liberação em instante aleatório entre 1 e 3 s: FIFO em {fifo}/{N}")
for k, v in bad.most_common(5): print("fora de ordem:", v, k)
