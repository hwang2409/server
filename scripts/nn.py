"""Core neural network implementation with layers, activations, loss functions, and training capabilities."""

from backend.apps.scripts.loader import endpoint
import json
import math
import random
from typing import List, Dict, Any, Tuple, Optional

# Utility functions
def sigmoid(x: float) -> float:
    """Sigmoid activation function."""
    return 1 / (1 + math.exp(-min(max(x, -500), 500)))  # Clamp to prevent overflow

def sigmoid_derivative(x: float) -> float:
    """Derivative of sigmoid function."""
    s = sigmoid(x)
    return s * (1 - s)

def relu(x: float) -> float:
    """ReLU activation function."""
    return max(0, x)

def relu_derivative(x: float) -> float:
    """Derivative of ReLU function."""
    return 1.0 if x > 0 else 0.0

def tanh(x: float) -> float:
    """Tanh activation function."""
    return math.tanh(x)

def tanh_derivative(x: float) -> float:
    """Derivative of tanh function."""
    t = tanh(x)
    return 1 - t * t

def mse_loss(predictions: List[float], targets: List[float]) -> float:
    """Mean squared error loss."""
    if len(predictions) != len(targets):
        raise ValueError("Predictions and targets must have same length")
    return sum((p - t) ** 2 for p, t in zip(predictions, targets)) / len(predictions)

def mse_derivative(predictions: List[float], targets: List[float]) -> List[float]:
    """Derivative of MSE loss."""
    if len(predictions) != len(targets):
        raise ValueError("Predictions and targets must have same length")
    return [2 * (p - t) / len(predictions) for p, t in zip(predictions, targets)]

class Layer:
    """Dense/fully connected layer."""
    
    def __init__(self, input_size: int, output_size: int, activation: str = "sigmoid"):
        self.input_size = input_size
        self.output_size = output_size
        self.activation = activation
        
        # Initialize weights and biases
        self.weights = [[random.gauss(0, 0.1) for _ in range(input_size)] for _ in range(output_size)]
        self.biases = [0.0] * output_size
        
        # For backpropagation
        self.last_inputs = []
        self.last_outputs = []
        self.last_raw_outputs = []
        
    def forward(self, inputs: List[float]) -> List[float]:
        """Forward pass through the layer."""
        if len(inputs) != self.input_size:
            raise ValueError(f"Expected {self.input_size} inputs, got {len(inputs)}")
        
        self.last_inputs = inputs.copy()
        raw_outputs = []
        
        for i in range(self.output_size):
            # Compute weighted sum
            weighted_sum = sum(w * x for w, x in zip(self.weights[i], inputs)) + self.biases[i]
            raw_outputs.append(weighted_sum)
        
        self.last_raw_outputs = raw_outputs.copy()
        
        # Apply activation function
        if self.activation == "sigmoid":
            self.last_outputs = [sigmoid(x) for x in raw_outputs]
        elif self.activation == "relu":
            self.last_outputs = [relu(x) for x in raw_outputs]
        elif self.activation == "tanh":
            self.last_outputs = [tanh(x) for x in raw_outputs]
        elif self.activation == "linear":
            self.last_outputs = raw_outputs.copy()
        else:
            raise ValueError(f"Unknown activation: {self.activation}")
        
        return self.last_outputs.copy()
    
    def backward(self, output_gradients: List[float], learning_rate: float = 0.01) -> List[float]:
        """Backward pass through the layer."""
        if len(output_gradients) != self.output_size:
            raise ValueError(f"Expected {self.output_size} gradients, got {len(output_gradients)}")
        
        # Apply activation derivative
        if self.activation == "sigmoid":
            activation_gradients = [g * sigmoid_derivative(raw) for g, raw in zip(output_gradients, self.last_raw_outputs)]
        elif self.activation == "relu":
            activation_gradients = [g * relu_derivative(raw) for g, raw in zip(output_gradients, self.last_raw_outputs)]
        elif self.activation == "tanh":
            activation_gradients = [g * tanh_derivative(raw) for g, raw in zip(output_gradients, self.last_raw_outputs)]
        elif self.activation == "linear":
            activation_gradients = output_gradients.copy()
        else:
            raise ValueError(f"Unknown activation: {self.activation}")
        
        # Compute input gradients
        input_gradients = [0.0] * self.input_size
        for j in range(self.input_size):
            for i in range(self.output_size):
                input_gradients[j] += activation_gradients[i] * self.weights[i][j]
        
        # Update weights and biases
        for i in range(self.output_size):
            # Update biases
            self.biases[i] -= learning_rate * activation_gradients[i]
            
            # Update weights
            for j in range(self.input_size):
                self.weights[i][j] -= learning_rate * activation_gradients[i] * self.last_inputs[j]
        
        return input_gradients

class NeuralNetwork:
    """Multi-layer neural network."""
    
    def __init__(self):
        self.layers = []
    
    def add_layer(self, input_size: int, output_size: int, activation: str = "sigmoid"):
        """Add a layer to the network."""
        layer = Layer(input_size, output_size, activation)
        self.layers.append(layer)
    
    def forward(self, inputs: List[float]) -> List[float]:
        """Forward pass through the entire network."""
        current = inputs
        for layer in self.layers:
            current = layer.forward(current)
        return current
    
    def train_step(self, inputs: List[float], targets: List[float], learning_rate: float = 0.01) -> float:
        """Perform one training step (forward + backward pass)."""
        # Forward pass
        predictions = self.forward(inputs)
        
        # Compute loss
        loss = mse_loss(predictions, targets)
        
        # Backward pass
        gradients = mse_derivative(predictions, targets)
        
        # Backpropagate through layers (in reverse order)
        for layer in reversed(self.layers):
            gradients = layer.backward(gradients, learning_rate)
        
        return loss
    
    def train(self, training_data: List[Tuple[List[float], List[float]]], epochs: int = 100, learning_rate: float = 0.01) -> List[float]:
        """Train the network on a dataset."""
        losses = []
        
        for epoch in range(epochs):
            epoch_loss = 0.0
            
            # Shuffle training data
            shuffled_data = training_data.copy()
            random.shuffle(shuffled_data)
            
            for inputs, targets in shuffled_data:
                loss = self.train_step(inputs, targets, learning_rate)
                epoch_loss += loss
            
            avg_loss = epoch_loss / len(training_data)
            losses.append(avg_loss)
        
        return losses
    
    def predict(self, inputs: List[float]) -> List[float]:
        """Make a prediction."""
        return self.forward(inputs)
    
    def get_weights(self) -> List[Dict[str, Any]]:
        """Get all weights and biases."""
        result = []
        for i, layer in enumerate(self.layers):
            result.append({
                "layer": i,
                "weights": layer.weights,
                "biases": layer.biases,
                "activation": layer.activation
            })
        return result

# Global network instance for API endpoints
network = NeuralNetwork()

@endpoint("/create_network", method="POST", description="Create a new neural network with specified architecture")
def create_network(layers: List[Dict[str, Any]]) -> str:
    """Create a new neural network.
    
    Args:
        layers: List of layer specifications, each with 'input_size', 'output_size', and optional 'activation'
    """
    global network
    network = NeuralNetwork()
    
    try:
        for layer_spec in layers:
            input_size = layer_spec.get('input_size')
            output_size = layer_spec.get('output_size')
            activation = layer_spec.get('activation', 'sigmoid')
            
            if input_size is None or output_size is None:
                return f"Error: Each layer must specify 'input_size' and 'output_size'"
            
            network.add_layer(input_size, output_size, activation)
        
        return f"Created neural network with {len(layers)} layers"
    except Exception as e:
        return f"Error creating network: {str(e)}"

@endpoint("/predict", method="POST", description="Make a prediction with the current network")
def predict(inputs: List[float]) -> Dict[str, Any]:
    """Make a prediction with the neural network."""
    try:
        if not network.layers:
            return {"error": "No network created. Use /create_network first."}
        
        predictions = network.predict(inputs)
        return {
            "inputs": inputs,
            "predictions": predictions
        }
    except Exception as e:
        return {"error": str(e)}

@endpoint("/train", method="POST", description="Train the network on provided data")
def train(training_data: List[List[List[float]]], epochs: int = 100, learning_rate: float = 0.01) -> Dict[str, Any]:
    """Train the neural network.
    
    Args:
        training_data: List of [inputs, targets] pairs
        epochs: Number of training epochs
        learning_rate: Learning rate for gradient descent
    """
    try:
        if not network.layers:
            return {"error": "No network created. Use /create_network first."}
        
        # Convert to list of tuples
        data = [(inputs, targets) for inputs, targets in training_data]
        
        losses = network.train(data, epochs, learning_rate)
        
        return {
            "epochs": epochs,
            "learning_rate": learning_rate,
            "final_loss": losses[-1] if losses else 0.0,
            "loss_history": losses
        }
    except Exception as e:
        return {"error": str(e)}

@endpoint("/train_xor", method="POST", description="Train the network on XOR problem (demo)")
def train_xor(epochs: int = 1000, learning_rate: float = 0.5) -> Dict[str, Any]:
    """Train the network on the XOR problem as a demonstration."""
    global network
    
    try:
        # Create a network suitable for XOR (2 inputs, 4 hidden, 1 output)
        network = NeuralNetwork()
        network.add_layer(2, 4, "sigmoid")
        network.add_layer(4, 1, "sigmoid")
        
        # XOR training data
        xor_data = [
            ([0.0, 0.0], [0.0]),
            ([0.0, 1.0], [1.0]),
            ([1.0, 0.0], [1.0]),
            ([1.0, 1.0], [0.0])
        ]
        
        losses = network.train(xor_data, epochs, learning_rate)
        
        # Test predictions
        test_results = []
        for inputs, expected in xor_data:
            prediction = network.predict(inputs)
            test_results.append({
                "inputs": inputs,
                "expected": expected[0],
                "predicted": prediction[0],
                "error": abs(prediction[0] - expected[0])
            })
        
        return {
            "message": "XOR training completed",
            "epochs": epochs,
            "final_loss": losses[-1] if losses else 0.0,
            "test_results": test_results
        }
    except Exception as e:
        return {"error": str(e)}

@endpoint("/get_info", method="GET", description="Get information about the current network")
def get_info() -> Dict[str, Any]:
    """Get information about the current neural network."""
    if not network.layers:
        return {"error": "No network created"}
    
    layer_info = []
    for i, layer in enumerate(network.layers):
        layer_info.append({
            "layer": i,
            "input_size": layer.input_size,
            "output_size": layer.output_size,
            "activation": layer.activation,
            "parameters": layer.input_size * layer.output_size + layer.output_size
        })
    
    total_params = sum(info["parameters"] for info in layer_info)
    
    return {
        "layers": len(network.layers),
        "layer_info": layer_info,
        "total_parameters": total_params
    }

@endpoint("/get_weights", method="GET", description="Get all weights and biases from the network")
def get_weights() -> Dict[str, Any]:
    """Get all weights and biases from the neural network."""
    if not network.layers:
        return {"error": "No network created"}
    
    return {
        "weights": network.get_weights()
    }