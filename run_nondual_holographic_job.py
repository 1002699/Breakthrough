from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2 as Sampler
from qiskit import QuantumCircuit
from qiskit.transpiler import generate_preset_pass_manager

# 1. Initialize the Qiskit Runtime Service using your credentials
service = QiskitRuntimeService(
    channel='ibm_quantum_platform',
    instance='crn:v1:bluemix:public:quantum-computing:us-east:a/fe6f5a4f78b74a9c99cd194a99aa5917:1665c0de-2e48-4077-a2dd-eda0f94a4840::'
)

# 2. Build the Non-Dual (+1, 0, -0) Qudit & ER=EPR Holographic Tensor Circuit
circ = QuantumCircuit(6, 6)

# Phase-gradient initialization representing the (+1, 0, -0) trifecta state manifold
circ.rx(-3.14159265/3, 0)
circ.rz(0.0, 0)           # Absolute Neutral State (0)
circ.rx(3.14159265/3, 1)  # Positive Vector (+1)
circ.rx(-3.14159265/3, 2) # Directional Null / Phase-Inverted Limit (-0)

# Ultralocal ER=EPR Entangling Wormhole Lattice Layer
circ.cz(0, 1)
circ.rzz(3.14159265/6, 1, 2)
circ.cz(2, 3)

# Symmetrized Readout mapping the non-dual continuous spectrum
circ.measure([0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5])

print("Circuit constructed successfully with non-dual trifecta and ER=EPR mapping.")

# 3. Select backend and generate hardware-compliant ISA circuit via Transpiler
backend = service.backend("ibm_marrakesh")
pm = generate_preset_pass_manager(backend=backend, optimization_level=1)
isa_circuit = pm.run(circ)

print("Circuit successfully transpiled to target hardware instruction set architecture (ISA).")

# 4. Execute via Qiskit Runtime Sampler
sampler = Sampler(backend)
job = sampler.run([isa_circuit], shots=1024)
print(f"Job submitted successfully! Job ID: {job.job_id()}")