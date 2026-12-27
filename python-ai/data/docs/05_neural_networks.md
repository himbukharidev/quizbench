# Neural Networks Basics

## Neurons and the Perceptron
An artificial neuron computes a weighted sum of its inputs and passes the result through an activation function. The perceptron is the simplest neural network and can learn linearly separable patterns. A perceptron fails on problems that are not linearly separable, such as the XOR problem. Stacking neurons into layers allows networks to learn complex non-linear patterns.

## Activation Functions
The sigmoid function squashes its input into the range between zero and one. The ReLU function returns the input if it is positive and zero otherwise. ReLU is popular in deep networks because it is simple and reduces the vanishing gradient problem. The softmax function converts a vector of scores into a probability distribution over classes.

## Layers of a Neural Network
The input layer receives the raw features of each example. Hidden layers transform the inputs through successive non-linear operations. The output layer produces the final prediction, such as class probabilities or a numeric value. A network with many hidden layers is called a deep neural network.

## Backpropagation
Backpropagation is the algorithm that computes the gradient of the loss with respect to every weight. It uses the chain rule to propagate errors backward from the output layer to the input layer. Gradient descent then uses these gradients to update the weights. Automatic differentiation in modern frameworks makes backpropagation efficient to run.

## Training Neural Networks
Weights are usually initialized randomly with small values to break symmetry. Mini-batch gradient descent updates the weights using small subsets of the training data. Dropout randomly disables neurons during training to reduce overfitting. Batch normalization stabilizes training and allows higher learning rates.
