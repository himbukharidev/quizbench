# Linear Regression

## What Is Linear Regression?
Linear regression predicts a continuous target value from one or more input features. Simple linear regression uses a single feature and fits a straight line through the data. Multiple linear regression uses several features by learning one weight for each feature. The intercept shifts the line and represents the prediction when all features are zero.

## The Cost Function
The cost function measures how far the model's predictions are from the true values. Mean squared error is the average of the squared differences between predictions and targets. Squaring the errors makes large mistakes count more heavily and keeps the cost positive. Training aims to find the parameters that minimize this cost function.

## Gradient Descent
Gradient descent is an iterative optimization algorithm used to minimize the cost function. It repeatedly updates the parameters in the direction opposite to the gradient. The learning rate controls the size of each update step. A learning rate that is too large can make training diverge, while one that is too small makes training very slow.

## Evaluating Regression Models
Mean absolute error reports the average absolute difference between predictions and actual values. Root mean squared error gives more weight to large errors and is in the same units as the target. The coefficient of determination, or R-squared, measures how much variance the model explains. An R-squared value close to one indicates a strong fit, while a value near zero indicates a weak fit.

## Overfitting and Regularization
Overfitting happens when a model memorizes the training data and performs poorly on new data. Ridge regression adds an L2 penalty that shrinks the weights toward zero. Lasso regression adds an L1 penalty that can force some weights to become exactly zero. Regularization reduces model complexity and helps improve generalization.
