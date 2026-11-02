import torch
import torch.nn as nn
import pennylane as qml
import numpy as np

class MagicStateBudget:
    def __init__(self, initial_budget: int = 50):
        self.budget = initial_budget
    def consume(self, amount: int = 1):
        self.budget = max(0, self.budget - amount)
    def is_exhausted(self) -> bool:
        return self.budget <= 0

dev = qml.device("default.qubit", wires=4)

@qml.qnode(dev, interface="torch", diff_method="backprop")
def mini_quantum_circuit(inputs, weights, clifford_mode=False):
    for i in range(4):
        qml.RX(inputs[i], wires=i)
    if clifford_mode:
        for i in range(4):
            qml.Hadamard(wires=i)
        for i in range(3):
            qml.CNOT(wires=[i, i+1])
    else:
        qml.templates.StronglyEntanglingLayers(weights, wires=range(4))
    return [qml.expval(qml.PauliZ(i)) for i in range(4)]

class QuantumCoprocessor(nn.Module):
    def __init__(self):
        super().__init__()
        self.weights = nn.Parameter(torch.randn(qml.templates.StronglyEntanglingLayers.shape(n_layers=2, n_wires=4)))
        self.projector = nn.Linear(16, 4)

    def forward(self, x, clifford_mode=False):
        angles = self.projector(x)
        outputs = [torch.stack(mini_quantum_circuit(angles[i], self.weights, clifford_mode)) for i in range(x.size(0))]
        return torch.stack(outputs)

class QuantumChatbotAgent:
    def __init__(self):
        self.q_processor = QuantumCoprocessor()
        self.budget = MagicStateBudget(initial_budget=20)

    def process_user_query(self, query: str) -> str:
        query_bytes = [ord(c) % 2 for c in query.ljust(16, ' ')[:16]]
        tensor_input = torch.tensor([query_bytes], dtype=torch.float32)
        
        is_clifford = self.budget.is_exhausted()
        mode_str = "Clifford-only (Budget Exhausted)" if is_clifford else f"Full Hybrid Quantum (Budget: {self.budget.budget})"
        
        q_out = self.q_processor(tensor_input, clifford_mode=is_clifford)
        self.budget.consume(1)
        
        stability_score = float(q_out.mean().item())
        status = "Nominal (Low Noise)" if stability_score > 0 else "Fluctuating (Error Syndrome Detected)"

        response = (
            f"🤖 **Quantum-Integrated Agent Response:**\n"
            f"- **Processed Query:** \"{query}\"\n"
            f"- **Quantum Mode:** {mode_str}\n"
            f"- **Qubit Stability Index:** {stability_score:.4f} ({status})\n"
        )
        return response

if __name__ == "__main__":
    agent = QuantumChatbotAgent()
    print("--- Interactive Quantum Chatbot Initialized ---")
    print(agent.process_user_query("Initialize quantum error correction sequence."))