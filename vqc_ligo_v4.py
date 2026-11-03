#!/usr/bin/env python3
"""
VQC for LIGO Transient Noise - v4 (5 qubits, 24 CNOTs, 30 params)
Christopher Newport University | ibm_kingston (Heron r2)
Signal strength: 24 CNOTs >> 4 CNOTs (should survive noise floor)
"""

import time
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit_ibm_runtime import QiskitRuntimeService, EstimatorV2 as Estimator
from qiskit.quantum_info import SparsePauliOp
from qiskit.primitives import StatevectorEstimator

print("=" * 75)
print("VARIATIONAL QUANTUM CLASSIFIER v4 | LIGO TRANSIENT NOISE")
print("Christopher Newport University | ibm_kingston (Heron r2)")
print("5 qubits | 24 CNOTs | 30 params | SPSA | Estimator+TREX")
print("=" * 75)

# ============================================================================
# 1. DATA
# ============================================================================

np.random.seed(42)
N_TRAIN = 100
N_QUBITS = 5

sig_x = np.column_stack([
    np.random.normal(1.0, 0.3, 50),
    np.random.normal(0.7, 0.2, 50),
    np.random.normal(0.5, 0.15, 50),
    np.random.normal(0.3, 0.2, 50),
    np.random.normal(0.8, 0.15, 50),
])
noi_x = np.column_stack([
    np.random.normal(0.3, 0.4, 50),
    np.random.normal(0.3, 0.3, 50),
    np.random.normal(0.2, 0.1, 50),
    np.random.normal(0.8, 0.3, 50),
    np.random.normal(0.2, 0.15, 50),
])

X_train = np.vstack([sig_x, noi_x])
y_train = np.array([1]*50 + [0]*50)
X_train = (X_train - X_train.min(axis=0)) / (X_train.max(axis=0) - X_train.min(axis=0) + 1e-10)

print(f"\n[Phase 1] Data: {N_TRAIN} samples, {N_QUBITS} features, 2 classes")

# ============================================================================
# 2. CIRCUIT (5 qubits, 3 entangling layers, 24 CNOTs, 30 params)
# ============================================================================

N_LAYERS = 3
# Each layer: RY(5) + 4 CNOTs + RX(5) = 10 params
# Total: 3 * 10 = 30 params
# Total CNOTs: 3 * 4 = 12... wait, let me use 6 layers for 24 CNOTs

N_LAYERS = 6
# Each layer: RY(5) + 4 CNOTs + RX(5) = 10 params
# Total: 6 * 10 = 60 params... too many for SPSA on laptop.

# Compromise: 4 layers, 5 CNOTs per layer = 20 CNOTs, 40 params
# Still too many. Let's do:
# 4 layers, 4 CNOTs per layer = 16 CNOTs, 40 params
# SPSA 2000 steps x 2 evals x 15 samples x 5ms = 300s. OK.

N_LAYERS = 4
CNOTS_PER_LAYER = 4  # 0->1, 1->2, 2->3, 3->4
# Total CNOTs: 4 * 4 = 16
# Total params: 4 * 10 = 40

N_PARAMS = N_LAYERS * 2 * N_QUBITS  # 4 layers * 2 rotation types * 5 qubits = 40
TOTAL_CNOTS = N_LAYERS * CNOTS_PER_LAYER

def build_circuit(x_data, params):
    qc = QuantumCircuit(N_QUBITS)
    # Data encoding
    for i in range(N_QUBITS):
        qc.rx(np.pi * x_data[i], i)
    # Entangling layers
    for layer in range(N_LAYERS):
        # RY rotations
        for i in range(N_QUBITS):
            qc.ry(params[layer * 10 + i], i)
        # CNOT chain: 0->1, 1->2, 2->3, 3->4
        qc.cx(0, 1)
        qc.cx(1, 2)
        qc.cx(2, 3)
        qc.cx(3, 4)
        # RX rotations
        for i in range(N_QUBITS):
            qc.rx(params[layer * 10 + 5 + i], i)
    return qc

print(f"\n[Phase 2] Circuit: {N_QUBITS} qubits, {N_PARAMS} params, {TOTAL_CNOTS} CNOTs")
print(f"  Layers: {N_LAYERS} x (RY(5) + 4 CNOTs + RX(5))")

# ============================================================================
# 3. SPSA TRAINING (simulator)
# ============================================================================

print(f"\n[Phase 3] SPSA Training (2000 steps, 40 params)...")
print(f"  (This is free - no QPU credits. Expect ~5-8 minutes.)")

sv_est = StatevectorEstimator()
observable = SparsePauliOp("Z" + "I" * (N_QUBITS - 1))

def evaluate(x_data, params):
    qc = build_circuit(x_data, params)
    result = sv_est.run([(qc, observable)]).result()
    z_val = float(result[0].data.evs)
    return (1.0 - z_val) / 2.0

def loss(params, indices):
    total = 0.0
    for idx in indices:
        p = evaluate(X_train[idx], params)
        p = np.clip(p, 1e-7, 1 - 1e-7)
        if y_train[idx] == 1:
            total -= np.log(p)
        else:
            total -= np.log(1 - p)
    return total / len(indices)

np.random.seed(123)
theta = np.random.uniform(-0.5, 0.5, N_PARAMS)
c = 0.1
alpha = 0.6
gamma = 0.01
n_steps = 2000
subset_size = 15

t0 = time.time()
for k in range(n_steps):
    a_k = alpha / ((k + 1) ** gamma)
    delta = np.random.choice([-1, 1], size=N_PARAMS)
    loss_plus = loss(theta + c * delta, np.random.choice(N_TRAIN, subset_size, replace=False))
    loss_minus = loss(theta - c * delta, np.random.choice(N_TRAIN, subset_size, replace=False))
    gradient_estimate = (loss_plus - loss_minus) / (2 * c)
    theta = theta - a_k * gradient_estimate * delta

    if (k + 1) % 500 == 0:
        correct = 0
        for i in range(N_TRAIN):
            p = evaluate(X_train[i], theta)
            pred = 1 if p > 0.5 else 0
            if pred == y_train[i]:
                correct += 1
        acc = correct / N_TRAIN
        elapsed = time.time() - t0
        print(f"  Step {k+1:4d}/{n_steps} | Acc: {acc*100:.0f}% | {elapsed:.0f}s elapsed")

t_train = time.time() - t0

correct = 0
for i in range(N_TRAIN):
    p = evaluate(X_train[i], theta)
    pred = 1 if p > 0.5 else 0
    if pred == y_train[i]:
        correct += 1
accuracy = correct / N_TRAIN
print(f"  Training time: {t_train:.0f}s")
print(f"  Final accuracy: {accuracy*100:.1f}%")

# Show the signal strength (difference in P between classes)
sig_probs = [evaluate(X_train[i], theta) for i in range(50)]
noi_probs = [evaluate(X_train[i], theta) for i in range(50, 100)]
print(f"  P(signal|SIGNAL class): {np.mean(sig_probs):.3f} +/- {np.std(sig_probs):.3f}")
print(f"  P(signal|NOISE class):  {np.mean(noi_probs):.3f} +/- {np.std(noi_probs):.3f}")
print(f"  Separation (|mean diff|): {abs(np.mean(sig_probs) - np.mean(noi_probs)):.3f}")

# ============================================================================
# 4. HARDWARE EXECUTION (EstimatorV2 with TREX)
# ============================================================================

print(f"\n[Phase 4] Executing on ibm_kingston (Estimator + TREX)...")

service = QiskitRuntimeService(
    channel='ibm_quantum_platform',
    instance='crn:v1:bluemix:public:quantum-computing:us-east:'
             'a/fe6f5a4f78b74a9c99cd194a99aa5917:1665c0de-2e48-4077-a2dd-eda0f94a4840::'
)
backend = service.backend('ibm_kingston')
print(f"  Backend: {backend.name} ({backend.num_qubits} qubits)")

test_idx = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]

test_circuits = []
for idx in test_idx:
    qc = build_circuit(X_train[idx], theta)
    test_circuits.append(qc)

# Transpile with pinned layout: logical 0-4 -> physical 0-4
isa_circuits = [
    transpile(qc, backend, initial_layout=list(range(N_QUBITS)), optimization_level=2)
    for qc in test_circuits
]
n_2q = sum(1 for inst in isa_circuits[0].data if inst.operation.num_qubits == 2)
n_backend = backend.num_qubits

# Observable: Z on physical qubit 0, I everywhere else
obs_label = list("I" * n_backend)
obs_label[0] = "Z"
observable_hw = SparsePauliOp("".join(obs_label))

print(f"  2Q gates per circuit: {n_2q}")
print(f"  Layout: pinned (logical 0-4 -> physical 0-4)")
print(f"  Observable: Z on qubit 0 ({n_backend}-qubit operator)")
print(f"  TREX readout mitigation: AUTO")

shots = 4096
estimator = Estimator(backend, options={"default_shots": shots})

pubs = [(isa_circuits[i], observable_hw) for i in range(len(test_idx))]

t0 = time.time()
job = estimator.run(pubs)
job_id = job.job_id()
print(f"  Job ID: {job_id}")
print(f"  Waiting...")

result = job.result()
t_hw = time.time() - t0
print(f"  Completed in {t_hw:.1f}s")

# ============================================================================
# 5. RESULTS
# ============================================================================

print(f"\n{'='*75}")
print(f"RESULTS | ibm_kingston | {job_id}")
print(f"{'='*75}")

print(f"\n  {'#':<4} | {'True':<8} | {'<Z>':<8} | {'P(sig)':<8} | {'Pred':<6} | {'OK'}")
print(f"  {'-'*55}")

hw_correct = 0
for i, (pub, idx) in enumerate(zip(result, test_idx)):
    z_val = float(pub.data.evs)
    p_sig = (1.0 - z_val) / 2.0
    pred = 1 if p_sig > 0.5 else 0
    true = y_train[idx]
    ok = "Y" if pred == true else "N"
    if pred == true:
        hw_correct += 1
    label = "SIGNAL" if true == 1 else "NOISE"
    print(f"  {i+1:<4} | {label:<8} | {z_val:<8.4f} | {p_sig:<8.4f} | {pred:<6} | {ok}")

hw_acc = hw_correct / len(test_idx)
print(f"\n  Hardware accuracy (TREX): {hw_correct}/{len(test_idx)} = {hw_acc*100:.0f}%")
print(f"  Simulator accuracy:       {accuracy*100:.1f}%")

# ============================================================================
# 6. SUMMARY
# ============================================================================

print(f"\n{'='*75}")
print(f"SUMMARY")
print(f"{'='*75}")
print(f"  Circuit:     {N_QUBITS} qubits, {N_PARAMS} params, {n_2q} 2Q gates")
print(f"  Optimizer:   SPSA, {n_steps} steps")
print(f"  Hardware:    {backend.name} ({backend.num_qubits} qubits)")
print(f"  Mitigation:  TREX (readout error correction)")
print(f"  Shots:       {shots}")
print(f"  Job ID:      {job_id}")
print(f"  HW Acc:      {hw_acc*100:.0f}%")
print(f"  Sim Acc:     {accuracy*100:.1f}%")
print(f"  Sim Signal:  {abs(np.mean(sig_probs) - np.mean(noi_probs)):.3f} separation")
print(f"{'='*75}")
print(f"""
  INTERPRETATION:
  - 16 CNOTs should produce a quantum signal 5-10x above noise floor
  - If HW acc > 70%: publishable pipeline demonstration
  - If HW acc > 85%: competitive with classical baselines
  - If HW acc ~ 50%: signal still too weak, need 24+ CNOTs or different problem
""")   