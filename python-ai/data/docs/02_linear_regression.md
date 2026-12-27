# Linear Regression

## Supervised Learning
Linear regression is a supervised learning method used to predict a continuous numeric value. For example, it can estimate house prices from features such as size and location.

The learning process uses labeled training examples to find the relationship between input features and the target value. The model learns parameters that reduce prediction error.

## The Linear Model
A simple linear regression model has one input feature and one target. It predicts the target using a slope and an intercept.

The equation y equals m times x plus b includes the coefficient m and the intercept b. The slope describes how the target changes when the input increases by one unit.

Multiple linear regression uses several input features. It combines feature values with learned coefficients to produce one numeric prediction.

## Cost Function
Training usually minimizes mean squared error. Mean squared error calculates the average of the squared differences between predicted values and actual values.

Squaring differences makes large errors more costly. It also makes the cost function smooth, which helps optimization algorithms find minimum values.

## Gradient Descent
Gradient descent is an optimization algorithm that changes model parameters to reduce cost. It calculates the gradient of the cost function and moves parameters in the opposite direction.

The learning rate controls the size of each update. A learning rate that is too small makes training slow, while a learning rate that is too large may cause divergence.

## Assumptions and Evaluation
Linear regression assumes a roughly linear relationship, independent observations, constant variance, and limited multicollinearity. Violating these assumptions may reduce model reliability.

The coefficient of determination, known as R-squared, measures how much target variance is explained by the model. A value near one indicates that the model explains more variance than a value near zero.

## Regularization
Regularization adds a penalty to the cost function to discourage large coefficients. Ridge regression uses an L2 penalty, while Lasso regression uses an L1 penalty.

Lasso can reduce some coefficients to exactly zero. Ridge generally keeps all coefficients but makes them smaller.

## Practical Training
Feature scaling helps gradient descent converge when input features have very different numerical ranges. It usually gives each feature a similar scale.

Cross-validation divides data into training and validation parts. It helps estimate how well the model will perform on unseen examples.
