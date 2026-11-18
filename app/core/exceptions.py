class AppError(Exception):
    # code: 机器读的，message: 人读的，status_code: HTTP 状态码
    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)