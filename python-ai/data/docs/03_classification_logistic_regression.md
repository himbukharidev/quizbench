# Classification and Logistic Regression

## Classification Basics
Classification is the task of assigning an input to one of a fixed set of discrete classes. Binary classification has exactly two classes, such as spam and not spam. Multi-class classification has more than two classes, such as recognizing handwritten digits. A classifier learns a decision boundary that separates the classes in feature space.

## Logistic Regression
Logistic regression is a linear model used for binary classification. It applies the sigmoid function to a weighted sum of the input features. The sigmoid function maps any real number to a value between zero and one. The output of logistic regression is interpreted as the probability that the input belongs to the positive class.

## Decision Boundaries
A decision boundary is the surface where a classifier switches from predicting one class to another. In logistic regression the boundary is a straight line when there are two features. The predicted class is positive when the probability is greater than or equal to a chosen threshold. Adjusting the threshold trades off false positives against false negatives.

## Evaluating Classifiers
Accuracy is the fraction of all predictions that are correct. Precision measures how many of the predicted positive cases are truly positive. Recall measures how many of the actual positive cases were correctly found. The F1 score is the harmonic mean of precision and recall.

## The Confusion Matrix
A confusion matrix summarizes predictions in a table of true and predicted labels. True positives are positive cases that were correctly predicted as positive. False positives occur when a negative case is incorrectly predicted as positive. False negatives occur when a positive case is incorrectly predicted as negative.
