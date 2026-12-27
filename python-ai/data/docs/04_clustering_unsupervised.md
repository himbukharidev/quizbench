# Clustering and Unsupervised Learning

## Unsupervised Learning
Unsupervised learning works with data that has no labels or target values. The goal is to discover hidden patterns, groups, or structure in the data. Clustering is the most common unsupervised learning task. Dimensionality reduction is another unsupervised task that compresses data into fewer features.

## The K-Means Algorithm
K-means partitions the data into K groups called clusters. It starts by choosing K initial centroids, one for each cluster. Each point is then assigned to the nearest centroid using a distance measure. The centroids are recomputed as the mean of their assigned points, and the process repeats until the clusters stop changing.

## Choosing the Number of Clusters
Choosing K in advance is one of the main challenges of K-means. The elbow method plots the within-cluster sum of squares against different values of K. The best K is often found at the bend of the curve where adding clusters gives little improvement. The silhouette score measures how similar a point is to its own cluster compared with other clusters.

## Distance Metrics
Euclidean distance is the straight-line distance between two points in feature space. Manhattan distance sums the absolute differences along each dimension. Cosine similarity measures the angle between two vectors and is popular for text data. Scaling features before clustering prevents large-valued features from dominating the distance calculation.

## Applications of Clustering
Customer segmentation groups users with similar purchasing behavior for targeted marketing. Document clustering organizes large collections of articles by topic. Image segmentation groups pixels that belong to the same object. Anomaly detection flags data points that do not belong to any dense cluster.
