from sklearn.preprocessing import MinMaxScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.neural_network import MLPClassifier
from imblearn.under_sampling import NearMiss
from imblearn.pipeline import Pipeline

def train_model(X_train, y_train, feature_range, k, version, hidden_layer_sizes, alpha, max_iter, random_state):
    categorical_cols = X_train.select_dtypes(include=['object']).columns
    numeric_cols = X_train.select_dtypes(exclude=['object']).columns
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', 'passthrough', numeric_cols),
            ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categorical_cols)
        ]
    )
    steps = [
        ('preprocessor', preprocessor),
        ('scaler', MinMaxScaler(feature_range=tuple(feature_range))),
        ('selector', SelectKBest(score_func=f_classif, k=k)),
        ('nearmiss', NearMiss(version=version)),
        ('nn', MLPClassifier(
            hidden_layer_sizes=tuple(hidden_layer_sizes), 
            alpha=alpha, 
            max_iter=max_iter, 
            random_state=random_state)
        )
    ]
    pipeline = Pipeline(steps)
    pipeline.fit(X_train, y_train)
    return pipeline